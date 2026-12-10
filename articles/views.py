from datetime import timedelta
from pathlib import Path
import re
from uuid import UUID

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, IntegrityError, transaction
from django.db.models import Avg, Count, F, Q, Sum
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import slugify
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_POST, require_safe

from forums.discussions import (
    article_code_thread_panels,
    article_thread_panels,
    heading_discussions,
    pdf_thread_panels,
)
from forums.forms import PdfPartThreadForm

from .embeds import preview_note_transclusions, render_markdown_with_embeds
from .forms import (
    CollectionForm,
    RatingForm,
    ReportForm,
    SemesterFilterForm,
    StudyPostForm,
)
from .images import prepare_article_image, referenced_image_ids, sync_article_images
from .markdown import (
    MAX_INLINE_LATEX_LENGTH,
    MAX_MARKDOWN_LENGTH,
    render_inline_latex,
    render_markdown,
    render_markdown_with_toc,
)
from .models import (
    ArticleImage,
    Bookmark,
    Collection,
    CollectionItem,
    Course,
    EditSuggestion,
    Lecturer,
    Notification,
    NoteFile,
    Rating,
    Report,
    Semester,
    StudyPost,
    Tag,
    Topic,
)
from .permissions import can_read_note
from .search import note_matches
from .sections import article_code_blocks, article_headings, has_markdown_sections, heading_embed_source
from .validators import MAX_SUMMARY_WORDS, MAX_TITLE_WORDS, count_words


def _parse_tag_filters(request) -> list[str]:
    seen = set()
    values = []
    for raw in request.GET.getlist("tag"):
        for part in raw.split(","):
            cleaned = part.strip().lstrip("#").strip()
            if not cleaned:
                continue
            key = cleaned.lower()
            if key not in seen:
                seen.add(key)
                values.append(cleaned)
    return values


def _published_tag_names(query: str) -> list[str]:
    tags = Tag.objects.filter(notes__status=StudyPost.Status.PUBLISHED).exclude(name__contains=",")
    if query:
        tags = tags.filter(name__icontains=query)
    return list(tags.order_by("name").values_list("name", flat=True).distinct()[:10])


def _split_course_input(raw: str) -> tuple[str, str]:
    cleaned = " ".join(raw.split())
    if not cleaned:
        return "", ""
    if "·" in cleaned:
        left, _, right = cleaned.partition("·")
        code = left.strip()[:20]
        name = right.strip()[:120]
        if name:
            return code, name
    return "", cleaned[:120]


def _find_existing_course(raw: str) -> Course | None:
    code, name = _split_course_input(raw)
    if not name:
        return None
    if code:
        match = (
            Course.objects.select_related("semester")
            .filter(code__iexact=code, name__iexact=name)
            .first()
        )
        if match is not None:
            return match
    return (
        Course.objects.select_related("semester")
        .filter(Q(name__iexact=name) | Q(code__iexact=name))
        .first()
    )


def _get_or_create_course(raw: str, semester_text: str = "") -> Course | None:
    existing = _find_existing_course(raw)
    if existing is not None:
        return existing
    code, name = _split_course_input(raw)
    if not name:
        return None
    semester_obj = None
    cleaned_sem = semester_text.strip()
    if re.fullmatch(r"[0-9]+", cleaned_sem):
        sem_num = int(cleaned_sem)
        if 1 <= sem_num <= 20:
            semester_obj, _ = Semester.objects.get_or_create(number=sem_num)
    try:
        with transaction.atomic():
            return Course.objects.create(code=code, name=name, semester=semester_obj)
    except IntegrityError:
        return _find_existing_course(raw)


def _get_or_create_topic(raw: str) -> Topic | None:
    cleaned = " ".join(raw.split())[:100]
    if not cleaned:
        return None
    existing = Topic.objects.filter(name__iexact=cleaned).first()
    if existing is not None:
        return existing
    try:
        with transaction.atomic():
            return Topic.objects.create(name=cleaned)
    except IntegrityError:
        return Topic.objects.filter(name__iexact=cleaned).first()


def _get_or_create_lecturer(raw: str) -> Lecturer | None:
    cleaned = " ".join(raw.split())[:120]
    if not cleaned:
        return None
    existing = Lecturer.objects.filter(name__iexact=cleaned).first()
    if existing is not None:
        return existing
    try:
        with transaction.atomic():
            return Lecturer.objects.create(name=cleaned)
    except IntegrityError:
        return Lecturer.objects.filter(name__iexact=cleaned).first()


def _course_suggestions(query: str, *, include_unused: bool = False) -> list[str]:
    visibility = Q(notes__status=StudyPost.Status.PUBLISHED)
    if include_unused:
        visibility |= Q(notes__isnull=True)
    qs = Course.objects.filter(visibility).distinct()
    if query:
        qs = qs.filter(Q(name__icontains=query) | Q(code__icontains=query))
    return [item.display_name for item in qs.order_by("name", "code")[:10]]


def _topic_suggestions(query: str, *, include_unused: bool = False) -> list[str]:
    visibility = Q(notes__status=StudyPost.Status.PUBLISHED)
    if include_unused:
        visibility |= Q(notes__isnull=True)
    qs = Topic.objects.filter(visibility).distinct()
    if query:
        qs = qs.filter(name__icontains=query)
    names = list(qs.order_by("name").values_list("name", flat=True)[:10])
    seen = {name.lower() for name in names}
    if len(names) < 10:
        legacy = StudyPost.objects.filter(status=StudyPost.Status.PUBLISHED).exclude(subject="")
        if query:
            legacy = legacy.filter(subject__icontains=query)
        for value in legacy.order_by("subject").values_list("subject", flat=True).distinct()[:10]:
            cleaned = value.strip()
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                names.append(cleaned)
                if len(names) >= 10:
                    break
    return names


def _lecturer_suggestions(query: str, *, include_unused: bool = False) -> list[str]:
    visibility = Q(notes__status=StudyPost.Status.PUBLISHED)
    if include_unused:
        visibility |= Q(notes__isnull=True)
    qs = Lecturer.objects.filter(visibility).distinct()
    if query:
        qs = qs.filter(name__icontains=query)
    names = list(qs.order_by("name").values_list("name", flat=True)[:10])
    seen = {name.lower() for name in names}
    if len(names) < 10:
        legacy = StudyPost.objects.filter(status=StudyPost.Status.PUBLISHED).exclude(lecturer="")
        if query:
            legacy = legacy.filter(lecturer__icontains=query)
        for value in legacy.order_by("lecturer").values_list("lecturer", flat=True).distinct()[:10]:
            cleaned = value.strip()
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                names.append(cleaned)
                if len(names) >= 10:
                    break
    return names


def explore(request):
    posts = (
        StudyPost.objects.filter(status=StudyPost.Status.PUBLISHED)
        .select_related("author", "course", "topic", "lecturer_profile")
        .prefetch_related("files", "tags")
        .annotate(rating_average=Avg("ratings__value"), rating_count=Count("ratings"))
    )
    query = request.GET.get("q", "").strip()
    tag_values = _parse_tag_filters(request)
    selected_tags = []
    seen_tag_keys = set()
    for tag_value in tag_values:
        resolved = Tag.objects.filter(
            Q(slug__iexact=tag_value) | Q(name__iexact=tag_value)
        ).first()
        dedupe_key = ("id", resolved.pk) if resolved else ("raw", tag_value.lower())
        if dedupe_key in seen_tag_keys:
            continue
        seen_tag_keys.add(dedupe_key)
        selected_tags.append({
            "tag": resolved,
            "label": resolved.name if resolved else tag_value,
            "value": resolved.slug if resolved else tag_value,
        })
        posts = posts.filter(
            Q(tags__slug__iexact=tag_value) | Q(tags__name__iexact=tag_value)
        )
    semester_filter = SemesterFilterForm(request.GET)
    semester = semester_filter.cleaned_data["semester"] if semester_filter.is_valid() else None
    course_param = request.GET.get("course", "").strip()
    selected_course = None
    course_query = ""
    if course_param.isdigit():
        selected_course = Course.objects.select_related("semester").filter(pk=int(course_param)).first()
        course_query = selected_course.display_name if selected_course else ""
    elif course_param:
        selected_course = _find_existing_course(course_param)
        course_query = selected_course.display_name if selected_course else course_param
    topic_query = request.GET.get("topic", "").strip()
    lecturer = request.GET.get("lecturer", "").strip()
    post_type = request.GET.get("type", "")
    academic_year = request.GET.get("year", "").strip()
    minimum_rating = request.GET.get("rating", "")
    sort = request.GET.get("sort", "latest")

    if query:
        posts = posts.filter(note_matches(query))
    if selected_course is not None:
        posts = posts.filter(course=selected_course)
    elif course_query:
        code_part, name_part = _split_course_input(course_query)
        course_q = Q(course__name__icontains=name_part) | Q(course__code__icontains=name_part)
        if code_part:
            course_q |= Q(course__code__icontains=code_part)
        posts = posts.filter(course_q)
    if topic_query:
        posts = posts.filter(Q(topic__name__icontains=topic_query) | Q(subject__icontains=topic_query))
    if lecturer:
        posts = posts.filter(
            Q(lecturer_profile__name__icontains=lecturer) | Q(lecturer__icontains=lecturer)
        )
    if semester is not None:
        legacy_semester = str(semester)
        if semester >= 0:
            # Older ranges remain discoverable from either endpoint.
            legacy_semester = rf"({semester}(\s*-\s*[0-9]+)?|[0-9]+\s*-\s*{semester})"
        posts = posts.filter(semester__iregex=rf"^\s*(semester\s+)?{legacy_semester}\s*$")
    if post_type in StudyPost.PostType.values:
        posts = posts.filter(post_type=post_type)
    if academic_year:
        posts = posts.filter(academic_year__icontains=academic_year)
    if minimum_rating in {"1", "2", "3", "4", "5"}:
        posts = posts.filter(rating_average__gte=int(minimum_rating))

    order_by = {
        "popular": ("-view_count", "-created_at"),
        "rating": (F("rating_average").desc(nulls_last=True), "-created_at"),
        "downloads": ("-download_count", "-created_at"),
    }.get(sort, ("-created_at",))
    posts = posts.distinct().order_by(*order_by)

    from django.core.paginator import Paginator

    page = Paginator(posts, 12).get_page(request.GET.get("page"))
    query_params = request.GET.copy()
    query_params.pop("page", None)
    query_params.pop("major", None)
    if not course_query:
        query_params.pop("course", None)
    if not topic_query:
        query_params.pop("topic", None)
    if not lecturer:
        query_params.pop("lecturer", None)
    if selected_tags:
        query_params.setlist("tag", [",".join(item["value"] for item in selected_tags)])
    else:
        query_params.pop("tag", None)
    for index, item in enumerate(selected_tags):
        remaining = [other["value"] for pos, other in enumerate(selected_tags) if pos != index]
        remove_params = query_params.copy()
        if remaining:
            remove_params.setlist("tag", [",".join(remaining)])
        else:
            remove_params.pop("tag", None)
        item["remove_query_string"] = remove_params.urlencode()
    tag_suggestions = list(
        Tag.objects.filter(notes__status=StudyPost.Status.PUBLISHED)
        .order_by("name")
        .values_list("name", flat=True)
        .distinct()[:24]
    )
    search_suggestions = list(
        posts.order_by("title").values_list("title", flat=True).distinct()[:12]
    )
    search_suggestions += list(
        Course.objects.filter(notes__status=StudyPost.Status.PUBLISHED)
        .order_by("name")
        .values_list("name", flat=True)
        .distinct()[:12]
    )
    search_suggestions += tag_suggestions[:12]
    saved_ids = (
        set(
            Bookmark.objects.filter(user=request.user).values_list("note_id", flat=True)
        )
        if request.user.is_authenticated
        else set()
    )
    return render(
        request,
        "articles/explore.html",
        {
            "page_obj": page,
            "posts": page.object_list,
            "query": query,
            "tag_input_value": ", ".join(item["label"] for item in selected_tags),
            "selected_tags": selected_tags,
            "course_query": course_query,
            "selected_course": selected_course,
            "topic_query": topic_query,
            "lecturer": lecturer,
            "semester_filter": semester_filter,
            "post_types": StudyPost.PostType.choices,
            "selected_type": post_type,
            "academic_year": academic_year,
            "minimum_rating": minimum_rating,
            "rating_options": (1, 2, 3, 4, 5),
            "sort": sort,
            "has_active_filters": any(
                (query, selected_tags, course_query, topic_query, lecturer, semester is not None, post_type, academic_year, minimum_rating)
            ),
            "saved_ids": saved_ids,
            "query_string": query_params.urlencode(),
            "search_suggestions": search_suggestions,
            "tag_suggestions": tag_suggestions,
        },
    )


@login_required
def dashboard(request):
    tab = request.GET.get("tab", "mine")
    mine = (
        StudyPost.objects.filter(author=request.user)
        .select_related("course")
        .annotate(rating_average=Avg("ratings__value"))
    )
    posts = mine
    if tab == "drafts":
        posts = mine.filter(status=StudyPost.Status.DRAFT)
    elif tab == "saved":
        posts = StudyPost.objects.filter(
            bookmarks__user=request.user, status=StudyPost.Status.PUBLISHED
        ).select_related("author", "course").annotate(
            rating_average=Avg("ratings__value")
        )
    elif tab in {"stats", "collections"}:
        posts = mine.none()

    stats = mine.aggregate(
        total=Count("id"),
        views=Sum("view_count"),
        downloads=Sum("download_count"),
    )
    collections = request.user.note_collections.prefetch_related("notes")
    unread_notifications = request.user.notifications.filter(is_read=False).select_related("note")
    collection_form = CollectionForm()
    context = {
        "tab": tab,
        "posts": posts,
        "published_count": mine.filter(status=StudyPost.Status.PUBLISHED).count(),
        "draft_count": mine.filter(status=StudyPost.Status.DRAFT).count(),
        "saved_count": Bookmark.objects.filter(
            user=request.user, note__status=StudyPost.Status.PUBLISHED
        ).count(),
        "stats": stats,
        "collections": collections,
        "collection_form": collection_form,
        "notifications": unread_notifications[:10],
        "unread_notification_count": unread_notifications.count(),
    }
    return render(request, "articles/dashboard.html", context)


@login_required
def create_post(request):
    if request.method == "POST":
        form = StudyPostForm(request.POST, request.FILES)
        if form.is_valid():
            post = save_note(form, request.user, request.POST.get("action"))
            messages.success(request, "Catatanmu berhasil disimpan.")
            if post.status == StudyPost.Status.DRAFT:
                return redirect("articles:edit", public_id=post.public_id)
            return redirect(post)
    else:
        form = StudyPostForm()
    return render(
        request,
        "articles/upload_wizard.html",
        {"form": form, "page_title": "Upload catatan"},
    )


@login_required
def edit_post(request, public_id):
    post = editable_note(request, public_id)
    revision = request.POST.get("edit_revision", post.updated_at.isoformat())
    status = 200
    if request.method == "POST":
        form = StudyPostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            try:
                post = save_note(form, request.user, request.POST.get("action"), revision=revision)
            except NoteRevisionConflict:
                form.add_error(None, "Catatan berubah sejak formulir dibuka. Muat ulang halaman sebelum menyimpan.")
                status = 409
            else:
                messages.success(request, "Perubahan berhasil disimpan.")
                if post.status == StudyPost.Status.DRAFT:
                    return redirect("articles:edit", public_id=post.public_id)
                return redirect(post)
    else:
        form = StudyPostForm(instance=post)
    return render(
        request,
        "articles/upload_wizard.html",
        {
            "form": form,
            "post": post,
            "existing_files": post.files.all(),
            "page_title": "Edit catatan",
            "edit_revision": revision,
        },
        status=status,
    )


class NoteRevisionConflict(Exception):
    pass


@transaction.atomic
def save_note(form, user, action, *, revision=None):
    post = form.save(commit=False)
    if post.pk is None:
        post.author = user
    else:
        # Keep a moderation decision made while the author was editing.
        current = get_object_or_404(StudyPost.objects.select_for_update().only("status", "updated_at"), pk=post.pk)
        if revision is not None and current.updated_at.isoformat() != revision:
            raise NoteRevisionConflict
        post.status = current.status
    if post.status != StudyPost.Status.HIDDEN or user.is_staff:
        post.status = StudyPost.Status.PUBLISHED if action == "publish" else StudyPost.Status.DRAFT
    course = _get_or_create_course(
        form.cleaned_data.get("course_text", ""),
        form.cleaned_data.get("semester", ""),
    )
    topic = _get_or_create_topic(form.cleaned_data.get("subject", ""))
    lecturer_obj = _get_or_create_lecturer(form.cleaned_data.get("lecturer", ""))
    post.course = course
    post.topic = topic
    post.subject = topic.name if topic else ""
    post.lecturer_profile = lecturer_obj
    post.lecturer = lecturer_obj.name if lecturer_obj else ""
    post.save()
    sync_article_images(post, user)
    _save_tags(post, form.cleaned_data.get("tags_text", ""))
    _sync_existing_files(
        post,
        form.cleaned_data.get("remove_file_ids", ()),
        form.cleaned_data.get("existing_file_order", ()),
    )
    _save_uploaded_files(post, form.cleaned_data.get("files", []))
    return post


@never_cache
@login_required
@require_safe
def search_tags(request):
    query = request.GET.get("q", "").strip()[:40]
    return JsonResponse({"results": _published_tag_names(query)})


@never_cache
@require_safe
def public_tag_search(request):
    query = request.GET.get("q", "").strip()[:40]
    return JsonResponse({"results": _published_tag_names(query)})


@never_cache
@login_required
@require_safe
def search_courses(request):
    query = request.GET.get("q", "").strip()[:120]
    return JsonResponse({"results": _course_suggestions(query, include_unused=True)})


@never_cache
@require_safe
def public_course_search(request):
    query = request.GET.get("q", "").strip()[:120]
    return JsonResponse({"results": _course_suggestions(query, include_unused=False)})


@never_cache
@login_required
@require_safe
def search_topics(request):
    query = request.GET.get("q", "").strip()[:100]
    return JsonResponse({"results": _topic_suggestions(query, include_unused=True)})


@never_cache
@require_safe
def public_topic_search(request):
    query = request.GET.get("q", "").strip()[:100]
    return JsonResponse({"results": _topic_suggestions(query, include_unused=False)})


@never_cache
@login_required
@require_safe
def search_lecturers(request):
    query = request.GET.get("q", "").strip()[:120]
    return JsonResponse({"results": _lecturer_suggestions(query, include_unused=True)})


@never_cache
@require_safe
def public_lecturer_search(request):
    query = request.GET.get("q", "").strip()[:120]
    return JsonResponse({"results": _lecturer_suggestions(query, include_unused=False)})


@login_required
@require_POST
def preview_article(request):
    source = request.POST.get("content", "")
    if len(source) > MAX_MARKDOWN_LENGTH:
        return HttpResponse("Artikel terlalu panjang untuk dipratinjau.", status=400)
    content_format = request.POST.get("format")
    if content_format == StudyPost.ContentFormat.LEGACY:
        response = render(request, "articles/partials/article_body.html", {
            "source": source,
            "content_format": content_format,
        })
    else:
        rendered, _ = render_markdown_with_embeds(source, request.user)
        response = HttpResponse(rendered)
    response["Cache-Control"] = "no-store"
    return response


@never_cache
@require_safe
def embed_note_search(request):
    query = request.GET.get("q", "").strip()[:100]
    exclude_raw = request.GET.get("exclude", "").strip()
    posts = StudyPost.objects.filter(status=StudyPost.Status.PUBLISHED).select_related("course")
    if exclude_raw:
        try:
            posts = posts.exclude(public_id=UUID(exclude_raw))
        except ValueError:
            pass
    if query:
        posts = posts.filter(note_matches(query)).distinct()
    posts = posts.order_by("-updated_at", "-pk")[:12]
    return JsonResponse(
        {
            "results": [
                {
                    "public_id": str(item.public_id),
                    "title": item.title,
                    "post_type": item.post_type,
                    "post_type_label": item.get_post_type_display(),
                    "course": item.course_label,
                }
                for item in posts
            ]
        }
    )


@never_cache
@require_safe
def embed_note_sections(request, public_id):
    note = get_object_or_404(StudyPost.objects.select_related("course"), public_id=public_id)
    if not can_read_note(request.user, note):
        raise Http404
    headings = article_headings(note)
    return JsonResponse(
        {
            "public_id": str(note.public_id),
            "title": note.title,
            "post_type": note.post_type,
            "post_type_label": note.get_post_type_display(),
            "headings": [
                {"anchor": item["anchor"], "title": item["title"], "level": int(item["level"])}
                for item in headings
            ],
        }
    )


@login_required
@require_POST
def embed_note_preview(request):
    source = request.POST.get("source", "")
    if len(source) > MAX_MARKDOWN_LENGTH:
        return JsonResponse({"message": "Teks terlalu panjang untuk dipratinjau."}, status=400)
    host_pk = None
    raw_host_id = request.POST.get("host_id", "").strip()
    if raw_host_id:
        try:
            host_uuid = UUID(raw_host_id)
        except ValueError:
            host_uuid = None
        if host_uuid is not None:
            host_pk = StudyPost.objects.filter(public_id=host_uuid).values_list("pk", flat=True).first()
    count, html, items = preview_note_transclusions(source, request.user, host_note_id=host_pk)
    response = JsonResponse({"count": count, "html": html, "items": items})
    response["Cache-Control"] = "no-store"
    return response


@login_required
@require_POST
def preview_inline_latex(request):
    text = request.POST.get("text", "")
    if len(text) > MAX_INLINE_LATEX_LENGTH:
        return JsonResponse(
            {"message": "Teks terlalu panjang untuk dipratinjau."},
            status=400,
        )
    multiline = request.POST.get("multiline") == "1"
    rendered = str(render_inline_latex(text, multiline=multiline))
    response = JsonResponse({"html": rendered, "has_math": "<math" in rendered})
    response["Cache-Control"] = "no-store"
    return response


@login_required
@require_POST
@transaction.atomic
def autosave_post(request, public_id):
    post = editable_note(request, public_id)
    title = request.POST.get("title", "").strip()
    content = request.POST.get("content", "")
    summary = request.POST.get("summary", "").strip()
    if (
        not title
        or count_words(title) > MAX_TITLE_WORDS
        or count_words(summary) > MAX_SUMMARY_WORDS
        or (
            post.content_format == StudyPost.ContentFormat.MARKDOWN
            and len(content) > MAX_MARKDOWN_LENGTH
        )
    ):
        return JsonResponse(
            {
                "saved": False,
                "message": f"Judul maksimal {MAX_TITLE_WORDS} kata dan deskripsi maksimal {MAX_SUMMARY_WORDS} kata; periksa juga panjang artikel.",
            },
            status=400,
        )
    revision = request.POST.get("revision")
    updated_at = now()
    if revision != post.updated_at.isoformat() or not StudyPost.objects.filter(
        pk=post.pk, status=StudyPost.Status.DRAFT, updated_at=post.updated_at
    ).update(title=title, content=content, summary=summary, updated_at=updated_at):
        return JsonResponse(
            {"saved": False, "message": "Draf berubah. Muat ulang halaman sebelum melanjutkan autosave."},
            status=409,
        )
    post.content = content
    sync_article_images(post, request.user)
    return JsonResponse({"saved": True, "revision": updated_at.isoformat()})


@login_required
@require_POST
def upload_article_image(request):
    try:
        file = prepare_article_image(request.FILES.get("image"))
    except ValidationError as exc:
        return JsonResponse({"message": exc.messages[0]}, status=400)

    # A form can receive images before its first save. Prune abandoned uploads.
    with transaction.atomic():
        abandoned = ArticleImage.objects.select_for_update().filter(
            uploader=request.user, note__isnull=True, created_at__lt=now() - timedelta(days=7),
        )
        abandoned_ids = list(abandoned.values_list("pk", flat=True))
        if abandoned_ids:
            retained_ids = set()
            pending = request.user.edit_suggestions.filter(status=EditSuggestion.Status.PENDING)
            for replacement in pending.values_list("replacement", flat=True).iterator():
                retained_ids.update(referenced_image_ids(replacement, "articles:image"))
            ArticleImage.objects.filter(pk__in=abandoned_ids).exclude(pk__in=retained_ids).delete()
    image = ArticleImage(uploader=request.user)
    image.file.save(f"{image.pk}.webp", file, save=False)
    try:
        image.save()
    except DatabaseError:
        image.file.delete(save=False)
        raise
    return JsonResponse({"url": reverse("articles:image", args=[image.pk])}, status=201)


@require_safe
def article_image(request, image_id):
    image = get_object_or_404(ArticleImage.objects.select_related("note"), pk=image_id)
    user = request.user
    if image.note_id and image.is_embedded:
        allowed = can_read_note(user, image.note)
    else:
        owner_id = image.note.author_id if image.note_id else image.uploader_id
        allowed = user.is_authenticated and (user.pk == owner_id or user.is_staff)
    if not allowed:
        raise Http404

    try:
        stream = image.file.open("rb")
    except OSError as exc:
        raise Http404 from exc
    response = FileResponse(stream, content_type="image/webp")
    response["Cache-Control"] = "private, no-store"
    return response


def _save_tags(post, raw_tags):
    tags = []
    for value in raw_tags.split(","):
        name = value.strip()
        if not name:
            continue
        tag = Tag.objects.filter(name=name).first()
        if tag is None and (slug := slugify(name)):
            tag, _ = Tag.objects.get_or_create(slug=slug, defaults={"name": name})
        if tag is not None:
            tags.append(tag)
    post.tags.set(tags)


def _sync_existing_files(post, remove_file_ids, existing_file_order):
    if remove_file_ids:
        post.files.filter(public_id__in=remove_file_ids).delete()
    existing = list(post.files.all())
    if not existing:
        return
    by_public_id = {note_file.public_id: note_file for note_file in existing}
    ordered = []
    seen = set()
    for public_id in existing_file_order:
        note_file = by_public_id.get(public_id)
        if note_file is not None and public_id not in seen:
            ordered.append(note_file)
            seen.add(public_id)
    for note_file in existing:
        if note_file.public_id not in seen:
            ordered.append(note_file)
    changed = []
    for index, note_file in enumerate(ordered):
        if note_file.position != index:
            note_file.position = index
            changed.append(note_file)
    if changed:
        NoteFile.objects.bulk_update(changed, ["position"])


def _save_uploaded_files(post, uploads):
    for position, upload in enumerate(uploads, start=post.files.count()):
        NoteFile.objects.create(
            note=post,
            file=upload,
            original_name=Path(upload.name).name[:255],
            position=position,
        )


def _build_note_embed_payload(note: StudyPost, section_anchor: str = "", embed_page: int = 1) -> dict:
    headings = article_headings(note)
    selected_heading = (
        next((item for item in headings if item["anchor"] == section_anchor), None)
        if section_anchor
        else None
    )
    safe_page = max(1, min(10000, embed_page))
    body_html = ""
    preview_url = ""
    files_payload = []
    if note.post_type == StudyPost.PostType.ARTICLE:
        if selected_heading is not None and "source_start" in selected_heading:
            body_html = str(
                render_markdown(
                    heading_embed_source(note.content, selected_heading),
                    namespace=f"semat-{note.pk}",
                )
            )
        elif note.content_format == StudyPost.ContentFormat.MARKDOWN:
            body_html = str(render_markdown(note.content, namespace=f"semat-{note.pk}"))
        else:
            body_html = render_to_string(
                "articles/partials/article_body.html",
                {"source": note.content, "content_format": note.content_format},
            )
    else:
        for note_file in note.files.all():
            files_payload.append(
                {
                    "public_id": str(note_file.public_id),
                    "name": note_file.original_name,
                    "preview_url": reverse("articles:preview", args=[note.public_id, note_file.public_id]),
                }
            )
        if files_payload:
            preview_url = files_payload[0]["preview_url"]

    return {
        "public_id": str(note.public_id),
        "title": note.title,
        "title_html": str(render_inline_latex(note.title)),
        "url": note.get_absolute_url(),
        "author": note.author.get_username(),
        "post_type": note.post_type,
        "post_type_label": note.get_post_type_display(),
        "course": note.course_label,
        "summary_html": str(render_inline_latex(note.summary)) if note.summary else "",
        "headings": [
            {"anchor": item["anchor"], "title": item["title"], "level": int(item["level"])}
            for item in headings
        ],
        "selected_section": selected_heading["anchor"] if selected_heading else "",
        "selected_section_title": selected_heading["title"] if selected_heading else "",
        "body_html": body_html,
        "preview_url": preview_url,
        "files": files_payload,
        "embed_page": safe_page,
    }


@never_cache
@require_safe
def embed_note_content(request, public_id):
    note = get_object_or_404(
        StudyPost.objects.select_related("author", "course").prefetch_related("files"),
        public_id=public_id,
    )
    if not can_read_note(request.user, note):
        raise Http404
    section_anchor = request.GET.get("bagian", "").strip()[:120]
    raw_embed_page = request.GET.get("embed_page", "").strip()
    embed_page = int(raw_embed_page) if raw_embed_page.isdigit() and 1 <= int(raw_embed_page) <= 10000 else 1
    return JsonResponse(_build_note_embed_payload(note, section_anchor, embed_page))


def post_detail(request, public_id):
    note = get_object_or_404(
        StudyPost.objects.select_related("author", "course", "topic", "lecturer_profile"),
        public_id=public_id,
    )
    if not can_read_note(request.user, note):
        raise Http404
    if request.method == "POST":
        if note.status != StudyPost.Status.PUBLISHED:
            raise Http404
        if not request.user.is_authenticated:
            messages.info(request, "Masuk dulu untuk berinteraksi dengan catatan.")
            return redirect("account_login")
        action = request.POST.get("action")
        if action == "bookmark":
            bookmark, created = Bookmark.objects.get_or_create(
                note=note, user=request.user
            )
            if not created:
                bookmark.delete()
                messages.success(request, "Catatan dihapus dari Tersimpan.")
            else:
                messages.success(request, "Catatan disimpan ke koleksimu.")
            return redirect(note)
        if action == "rate":
            form = RatingForm(request.POST)
            if form.is_valid():
                rating, created = Rating.objects.update_or_create(
                    note=note,
                    author=request.user,
                    defaults={"value": form.cleaned_data["value"]},
                )
                if created and note.author_id != request.user.id:
                    Notification.objects.create(
                        user=note.author,
                        note=note,
                        message=f"{request.user.get_username()} memberi nilai pada catatanmu.",
                        target_url=note.get_absolute_url(),
                    )
                if request.headers.get("x-requested-with") == "XMLHttpRequest":
                    return JsonResponse(
                        {
                            "saved": True,
                            "value": rating.value,
                            "average": note.average_rating,
                            "count": note.ratings.count(),
                        }
                    )
                request.session[f"catetpacil_skip_view_{note.pk}"] = True
                messages.success(request, "Nilaimu berhasil disimpan.")
                return redirect(note)
        elif action == "report":
            form = ReportForm(request.POST)
            if form.is_valid():
                Report.objects.create(
                    note=note,
                    reporter=request.user,
                    reason=form.cleaned_data["reason"],
                    details=form.cleaned_data["details"],
                )
                messages.success(request, "Laporan diterima. Terima kasih sudah membantu.")
                return redirect(note)
        elif action == "collection":
            raw_collection_id = request.POST.get("collection", "")
            try:
                collection_uuid = UUID(raw_collection_id)
            except ValueError as exc:
                raise Http404 from exc
            collection = get_object_or_404(
                Collection, public_id=collection_uuid, user=request.user
            )
            CollectionItem.objects.get_or_create(collection=collection, note=note)
            messages.success(request, f"Catatan ditambahkan ke {collection.name}.")
            return redirect(note)
        messages.error(request, "Periksa isian formulir lalu coba lagi.")

    is_saved = request.user.is_authenticated and Bookmark.objects.filter(
        note=note, user=request.user
    ).exists()
    existing_rating = (
        Rating.objects.filter(note=note, author=request.user).first()
        if request.user.is_authenticated
        else None
    )
    related_posts = StudyPost.objects.filter(status=StudyPost.Status.PUBLISHED).exclude(
        pk=note.pk
    )
    if note.course_id:
        related_posts = related_posts.filter(course_id=note.course_id)
    elif note.semester:
        related_posts = related_posts.filter(semester__iexact=note.semester)
    related = (
        related_posts.select_related("author", "course")
        .prefetch_related("tags")
        .annotate(rating_average=Avg("ratings__value"))[:4]
    )
    context = {
        "post": note,
        "files": note.files.all(),
        "comments": note.comments.filter(parent__isnull=True).select_related("author").prefetch_related("replies__author"),
        "rating_form": RatingForm(instance=existing_rating),
        "report_form": ReportForm(),
        "is_saved": is_saved,
        "collections": request.user.note_collections.all() if request.user.is_authenticated else [],
        "related": related,
        "rating_average": note.average_rating,
        "rating_count": note.ratings.count(),
    }
    headings = []
    code_blocks = []
    if has_markdown_sections(note):
        body, headings = render_markdown_with_embeds(note.content, request.user, host_note_id=note.pk)
        code_blocks = article_code_blocks(note)
        context["article_body"] = body
        context["article_toc"] = headings
        context["article_code_blocks"] = code_blocks
        context["inline_sections"], context["comments"] = heading_discussions(headings, context["comments"])
    threads, detached_heading_threads = article_thread_panels(note, headings)
    code_line_groups, detached_code_threads = article_code_thread_panels(note, code_blocks)
    context["code_line_groups"] = code_line_groups
    context["previous_section_threads"] = [*detached_heading_threads, *detached_code_threads]
    article_section_threads = []
    for section in context.get("inline_sections", []):
        section["threads"] = threads[section["anchor"]]
        for thread in section["threads"]:
            article_section_threads.append({"section": section, "thread": thread})
    context["article_section_threads"] = article_section_threads

    embedded_note = None
    raw_embed = request.GET.get("embed", "").strip()
    raw_embed_page = request.GET.get("embed_page", "").strip()
    embed_page = int(raw_embed_page) if raw_embed_page.isdigit() and 1 <= int(raw_embed_page) <= 10000 else 1
    if raw_embed:
        try:
            embed_uuid = UUID(raw_embed)
        except ValueError:
            embed_uuid = None
        if embed_uuid is not None:
            candidate = (
                StudyPost.objects.select_related("author", "course")
                .prefetch_related("files")
                .filter(public_id=embed_uuid)
                .first()
            )
            if candidate is not None and can_read_note(request.user, candidate):
                embedded_note = _build_note_embed_payload(
                    candidate,
                    request.GET.get("bagian", "").strip()[:120],
                    embed_page,
                )
    context["embedded_note"] = embedded_note
    context["side_by_side_open"] = bool(
        note.post_type == StudyPost.PostType.PDF
        or embedded_note is not None
        or request.GET.get("side") == "1"
    )

    if note.post_type == StudyPost.PostType.PDF:
        pdf_files = list(context["files"])
        active_file = pdf_files[0] if pdf_files else None
        raw_file_id = request.GET.get("file", "").strip()
        if raw_file_id and pdf_files:
            try:
                file_uuid = UUID(raw_file_id)
                active_file = next((item for item in pdf_files if item.public_id == file_uuid), active_file)
            except ValueError:
                pass
        raw_page = request.GET.get("page", "").strip()
        initial_page = int(raw_page) if raw_page.isdigit() and 1 <= int(raw_page) <= 10000 else 1
        pdf_threads, pdf_page_groups = pdf_thread_panels(note)
        context.update(
            {
                "active_pdf_file": active_file,
                "initial_pdf_page": initial_page,
                "pdf_threads": pdf_threads,
                "pdf_page_groups": pdf_page_groups,
                "pdf_thread_form": PdfPartThreadForm(
                    note=note,
                    initial={"note_file": active_file, "pdf_page": initial_page},
                ),
            }
        )
    return render(request, "articles/detail.html", context)


@require_POST
def record_view(request, public_id):
    note_pk = get_object_or_404(StudyPost.objects.only("pk"), public_id=public_id).pk
    if request.session.pop(f"catetpacil_skip_view_{note_pk}", False):
        return HttpResponse(status=204)
    if not StudyPost.objects.filter(pk=note_pk, status=StudyPost.Status.PUBLISHED).update(
        view_count=F("view_count") + 1
    ):
        raise Http404
    return HttpResponse(status=204)


def editable_note(request, public_id):
    note = get_object_or_404(StudyPost, public_id=public_id)
    if request.user.pk != note.author_id and not request.user.is_staff:
        raise PermissionDenied
    return note


@xframe_options_sameorigin
def preview_file(request, public_id, file_id):
    note = get_object_or_404(StudyPost, public_id=public_id)
    if not can_read_note(request.user, note):
        raise Http404
    note_file = get_object_or_404(NoteFile, note=note, public_id=file_id)
    try:
        stream = note_file.file.open("rb")
    except OSError as exc:
        raise Http404 from exc
    return FileResponse(
        stream,
        content_type="application/pdf",
        filename=Path(note_file.original_name).name,
    )


@require_POST
def download_file(request, public_id, file_id):
    note = get_object_or_404(StudyPost, public_id=public_id)
    if not can_read_note(request.user, note):
        raise Http404
    note_file = get_object_or_404(NoteFile, note=note, public_id=file_id)
    StudyPost.objects.filter(pk=note.pk).update(download_count=F("download_count") + 1)
    try:
        stream = note_file.file.open("rb")
    except OSError as exc:
        raise Http404 from exc
    return FileResponse(
        stream,
        as_attachment=True,
        filename=Path(note_file.original_name).name,
    )


@login_required
def delete_post(request, public_id):
    post = editable_note(request, public_id)
    if request.method == "POST":
        post.delete()
        messages.success(request, "Catatan berhasil dihapus.")
        return redirect("articles:dashboard")
    return render(request, "articles/post_confirm_delete.html", {"post": post})


@login_required
def create_collection(request):
    target = f"{reverse('articles:dashboard')}?tab=collections"
    if request.method == "POST":
        form = CollectionForm(request.POST, user=request.user)
        if form.is_valid():
            collection = form.save(commit=False)
            collection.user = request.user
            collection.save()
            messages.success(request, "Folder koleksi dibuat.")
            return redirect(target)
        error_message = next(iter(form.errors.get("name", ())), "Nama folder belum valid. Coba gunakan nama lain.")
        messages.error(request, error_message)
    return redirect(target)


@login_required
def collection_detail(request, public_id):
    collection = get_object_or_404(
        Collection.objects.prefetch_related("notes__author", "notes__course"),
        user=request.user,
        public_id=public_id,
    )
    notes = (
        collection.notes.filter(status=StudyPost.Status.PUBLISHED)
        .select_related("author", "course")
        .prefetch_related("tags")
        .annotate(rating_average=Avg("ratings__value"))
    )
    return render(
        request,
        "articles/collection_detail.html",
        {
            "collection": collection,
            "notes": notes,
            "rename_form": CollectionForm(instance=collection, user=request.user),
        },
    )


@login_required
@require_POST
def rename_collection(request, public_id):
    collection = get_object_or_404(Collection, user=request.user, public_id=public_id)
    form = CollectionForm(request.POST, instance=collection, user=request.user)
    if form.is_valid():
        form.save()
        messages.success(request, "Nama folder diperbarui.")
    else:
        error_message = next(iter(form.errors.get("name", ())), "Nama folder belum valid. Coba gunakan nama lain.")
        messages.error(request, error_message)
    return redirect("articles:collection_detail", public_id=collection.public_id)


@login_required
@require_POST
def delete_collection(request, public_id):
    collection = get_object_or_404(Collection, user=request.user, public_id=public_id)
    collection.delete()
    messages.success(request, "Folder koleksi dihapus.")
    return redirect(f"{reverse('articles:dashboard')}?tab=collections")


@login_required
@require_POST
def remove_from_collection(request, public_id, note_id):
    collection = get_object_or_404(Collection, user=request.user, public_id=public_id)
    note = get_object_or_404(StudyPost, public_id=note_id)
    CollectionItem.objects.filter(collection=collection, note=note).delete()
    messages.success(request, "Catatan dikeluarkan dari folder.")
    return redirect("articles:collection_detail", public_id=collection.public_id)


@login_required
@require_POST
def mark_notification_read(request, notification_id):
    notification = get_object_or_404(Notification, pk=notification_id, user=request.user)
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read"])
    if request.POST.get("open") == "1":
        target = notification.get_target_url()
        if target and url_has_allowed_host_and_scheme(
            target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            return redirect(target)
    return redirect("articles:dashboard")


@login_required
@require_POST
def mark_all_notifications_read(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    messages.success(request, "Semua notifikasi ditandai sudah dibaca.")
    return redirect("articles:dashboard")
