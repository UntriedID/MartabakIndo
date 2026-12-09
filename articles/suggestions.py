from difflib import unified_diff

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import OperationalError, connection, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now
from django.views.decorators.http import require_http_methods, require_safe

from forums.models import Thread

from .forms import EditSuggestionForm, SuggestionDecisionForm
from .images import sync_article_images
from .markdown import markdown_headings
from .models import EditSuggestion, Notification, StudyPost
from .permissions import readable_notes
from .sections import article_headings, heading_fingerprint, resolve_heading, replace_section, section_source


def _can_review(user, note):
    return user.pk == note.author_id or user.is_staff


def _suggestions_for(user, note):
    suggestions = note.edit_suggestions.select_related("note", "author", "reviewer")
    return suggestions if _can_review(user, note) else suggestions.filter(author=user)


@login_required
@require_safe
def suggestion_list(request, public_id):
    note = get_object_or_404(StudyPost.objects.filter(readable_notes(request.user)), public_id=public_id)
    page = Paginator(_suggestions_for(request.user, note), 20).get_page(request.GET.get("page"))
    return render(request, "articles/suggestion_list.html", {"note": note, "page_obj": page})


@login_required
@require_http_methods(["GET", "POST", "HEAD"])
def create_suggestion(request, public_id, heading_anchor):
    note = get_object_or_404(StudyPost, public_id=public_id, status=StudyPost.Status.PUBLISHED)
    headings = article_headings(note)
    heading = next((item for item in headings if item["anchor"] == heading_anchor and "source_start" in item), None)
    if heading is None:
        raise Http404
    original = section_source(note.content, heading)
    fingerprint = heading_fingerprint(note.content, headings, heading)
    initial = {"revision": note.updated_at.isoformat(), "replacement": original.strip("\r\n")}
    form = EditSuggestionForm(request.POST if request.method == "POST" else None, initial=initial)
    status = 200
    if request.method == "POST" and form.is_valid():
        if fingerprint is None or form.cleaned_data["revision"] != initial["revision"]:
            form.add_error(None, "Bagian berubah atau tidak dapat dikenali. Buka kembali artikel sebelum mengirim usulan.")
            status = 409
        else:
            replacement = form.cleaned_data["replacement"].strip("\r\n")
            try:
                replace_section(note.content, headings, heading, replacement)
            except ValidationError as exc:
                form.add_error("replacement", exc)
            else:
                with transaction.atomic():
                    current = get_object_or_404(StudyPost.objects.select_for_update(), pk=note.pk, status=StudyPost.Status.PUBLISHED)
                    if current.updated_at != note.updated_at:
                        form.add_error(None, "Bagian berubah. Buka kembali artikel sebelum mengirim usulan.")
                        status = 409
                    else:
                        suggestion = EditSuggestion.objects.create(
                            note=current, author=request.user, heading_title=heading["title"],
                            heading_fingerprint=fingerprint, original=original, replacement=replacement,
                            reason=form.cleaned_data["reason"],
                        )
                        if note.author_id != request.user.pk:
                            Notification.objects.create(
                                user=note.author, note=note, message="Ada saran edit baru untuk artikelmu.",
                                target_url=suggestion.get_absolute_url(),
                            )
                        messages.success(request, "Saran edit dikirim untuk ditinjau.")
                        return redirect(suggestion)
    return render(request, "articles/suggestion_form.html", {
        "note": note, "section": heading, "form": form,
    }, status=status)


def _section_is_current(note, suggestion, heading):
    return bool(heading and "source_start" in heading and section_source(note.content, heading) == suggestion.original)


class SuggestionConflict(Exception):
    pass


@transaction.atomic
def _resolve_suggestion(user, note_id, suggestion_id, action, review_note):
    note = get_object_or_404(StudyPost.objects.select_for_update().filter(readable_notes(user)), pk=note_id)
    suggestion = get_object_or_404(EditSuggestion.objects.select_for_update(), pk=suggestion_id, note=note)
    if action == "withdraw":
        if user.pk != suggestion.author_id:
            raise PermissionDenied
    elif not _can_review(user, note):
        raise PermissionDenied
    if suggestion.status != EditSuggestion.Status.PENDING:
        raise SuggestionConflict("Saran ini sudah diputuskan.")

    resolved_at = now()
    fingerprint = suggestion.heading_fingerprint
    if action == "accept":
        headings = article_headings(note)
        heading = resolve_heading(note.content, headings, suggestion.heading_title, fingerprint)
        if note.status != StudyPost.Status.PUBLISHED or not _section_is_current(note, suggestion, heading):
            raise SuggestionConflict("Saran sudah tidak sesuai dengan artikel. Minta pengusul mengirim saran baru.")
        candidate = replace_section(note.content, headings, heading, suggestion.replacement)
        if not StudyPost.objects.filter(pk=note.pk, updated_at=note.updated_at).update(content=candidate, updated_at=resolved_at):
            raise SuggestionConflict("Artikel baru saja berubah. Tinjau kembali saran ini.")
        if fingerprint:
            new_headings = markdown_headings(candidate)
            new_heading = next(item for item in new_headings if item["anchor"] == heading["anchor"])
            new_fingerprint = heading_fingerprint(candidate, new_headings, new_heading)
            if new_fingerprint is not None and new_fingerprint != fingerprint:
                Thread.objects.filter(
                    note=note, heading_title=suggestion.heading_title, heading_fingerprint=fingerprint,
                ).update(heading_fingerprint=new_fingerprint, updated_at=resolved_at)
                fingerprint = new_fingerprint
        note.content = candidate
        sync_article_images(note, suggestion.author)

    statuses = {
        "accept": EditSuggestion.Status.ACCEPTED,
        "reject": EditSuggestion.Status.REJECTED,
        "withdraw": EditSuggestion.Status.WITHDRAWN,
    }
    if not EditSuggestion.objects.filter(pk=suggestion.pk, status=EditSuggestion.Status.PENDING).update(
        status=statuses[action], reviewer=None if action == "withdraw" else user,
        review_note="" if action == "withdraw" else review_note, heading_fingerprint=fingerprint,
        resolved_at=resolved_at, updated_at=resolved_at,
    ):
        raise SuggestionConflict("Saran ini sudah diputuskan.")
    recipient_id = note.author_id if action == "withdraw" else suggestion.author_id
    if recipient_id != user.pk:
        Notification.objects.create(
            user_id=recipient_id, note=note,
            message=f"Saran edit artikel {statuses[action].label.lower()}.",
            target_url=suggestion.get_absolute_url(),
        )


@login_required
@require_http_methods(["GET", "POST", "HEAD"])
def suggestion_detail(request, public_id, suggestion_id):
    note = get_object_or_404(StudyPost.objects.filter(readable_notes(request.user)), public_id=public_id)
    suggestion = get_object_or_404(_suggestions_for(request.user, note), public_id=suggestion_id)
    form = SuggestionDecisionForm(request.POST if request.method == "POST" else None)
    status = 200
    if request.method == "POST" and form.is_valid():
        try:
            _resolve_suggestion(request.user, note.pk, suggestion.pk, **form.cleaned_data)
        except SuggestionConflict as exc:
            form.add_error(None, str(exc))
            status = 409
        except ValidationError as exc:
            form.add_error(None, exc)
            status = 409
        except OperationalError as exc:
            if connection.vendor != "sqlite" or "locked" not in str(exc).lower():
                raise
            form.add_error(None, "Saran sedang diperbarui. Coba lagi.")
            status = 409
        else:
            messages.success(request, "Keputusan saran edit tersimpan.")
            return redirect(suggestion)
        suggestion.refresh_from_db()
        note.refresh_from_db()

    headings = article_headings(note)
    section = resolve_heading(note.content, headings, suggestion.heading_title, suggestion.heading_fingerprint)
    diff = "\n".join(unified_diff(
        suggestion.original.strip("\r\n").splitlines(), suggestion.replacement.splitlines(),
        fromfile="Sebelum", tofile="Usulan", lineterm="",
    ))
    pending = suggestion.status == EditSuggestion.Status.PENDING
    return render(request, "articles/suggestion_detail.html", {
        "note": note, "suggestion": suggestion, "form": form, "diff": diff, "section": section,
        "can_review": pending and _can_review(request.user, note),
        "can_withdraw": pending and request.user.pk == suggestion.author_id,
        "can_accept": note.status == StudyPost.Status.PUBLISHED and _section_is_current(note, suggestion, section),
    }, status=status)
