from uuid import UUID

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, IntegerField, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from articles.embeds import resolve_note_transclusions
from articles.markdown import markdown_excerpt, render_markdown, render_markdown_with_toc
from articles.models import Notification, StudyPost
from articles.permissions import can_read_note
from articles.sections import (
    article_code_blocks,
    article_headings,
    code_block_excerpt,
    has_markdown_sections,
    heading_fingerprint,
)

from .discussions import can_read_thread, heading_discussions, readable_threads
from .forms import (
    LINKABLE_NOTES,
    BountyReviewForm,
    BountySubmissionForm,
    CodeLineThreadForm,
    CommentForm,
    PdfPartThreadForm,
    ReplyForm,
    ThreadForm,
)
from .images import claim_forum_images
from .models import BodyFormat, BountySubmission, Comment, Reply, ReplyVote, Thread, ThreadVote, VoteValue
from .search import thread_matches

THREAD_REPLIES_PER_PAGE = 30


def _skip_note_view_after_comment(request, note):
    if note.status == StudyPost.Status.PUBLISHED:
        request.session[f"catetpacil_skip_view_{note.pk}"] = True


@login_required
@require_POST
def add_comment(request, public_id):
    note = get_object_or_404(StudyPost, public_id=public_id)
    if note.status != StudyPost.Status.PUBLISHED:
        raise Http404

    form = CommentForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Komentar belum terkirim. Periksa isi komentarmu.")
        _skip_note_view_after_comment(request, note)
        return redirect(note)

    parent_id = request.POST.get("parent", "").strip()
    parent = None
    if parent_id:
        try:
            parent = note.comments.get(public_id=UUID(parent_id), parent__isnull=True)
        except (ValueError, Comment.DoesNotExist):
            raise Http404 from None

    if request.POST.get("heading") or (parent is not None and parent.heading_anchor):
        messages.error(request, "Gunakan Diskusi di bawah judul untuk membahas bagian artikel.")
        _skip_note_view_after_comment(request, note)
        return redirect(note)

    comment = form.save(commit=False)
    comment.author = request.user
    comment.note = note
    comment.parent = parent
    comment.save()

    target_url = f"{note.get_absolute_url()}#diskusi"
    if note.author_id != request.user.id:
        Notification.objects.create(
            user=note.author,
            note=note,
            message=f"{request.user.get_username()} mengomentari catatanmu.",
            target_url=target_url,
        )
    if parent is not None and parent.author_id not in {request.user.id, note.author_id}:
        Notification.objects.create(
            user=parent.author,
            note=note,
            message=f"{request.user.get_username()} membalas komentarmu di {note.title[:80]}.",
            target_url=target_url,
        )
    messages.success(request, "Komentarmu berhasil dikirim.")
    _skip_note_view_after_comment(request, note)
    return redirect(note)


@login_required
@require_http_methods(["GET", "POST", "HEAD"])
def edit_comment(request, public_id, comment_id):
    comment = editable_comment(request, public_id, comment_id)
    form = CommentForm(request.POST if request.method == "POST" else None, instance=comment)
    if request.method == "POST" and form.is_valid():
        form.save()
        _skip_note_view_after_comment(request, comment.note)
        return redirect(comment.note)
    return render(request, "forums/comment_form.html", {"comment": comment, "form": form})


@login_required
@require_http_methods(["GET", "POST", "HEAD"])
def delete_comment(request, public_id, comment_id):
    comment = editable_comment(request, public_id, comment_id)
    if request.method == "POST":
        comment.delete()
        _skip_note_view_after_comment(request, comment.note)
        return redirect(comment.note)
    return render(request, "forums/comment_form.html", {"comment": comment})


def editable_comment(request, public_id, comment_id):
    comment = get_object_or_404(
        Comment.objects.select_related("note"),
        public_id=comment_id,
        note__public_id=public_id,
    )
    if not can_read_note(request.user, comment.note):
        raise Http404
    if request.user.pk != comment.author_id and not request.user.is_staff:
        raise PermissionDenied
    return comment


def _thread_vote_score_subquery():
    return Coalesce(
        Subquery(
            ThreadVote.objects.filter(thread=OuterRef("pk"))
            .values("thread")
            .annotate(total=Sum("value"))
            .values("total"),
            output_field=IntegerField(),
        ),
        0,
    )


class ThreadList(ListView):
    paginate_by = 20
    is_bounty = False

    def get_queryset(self):
        self.query = self.request.GET.get("q", "").strip()[:100]
        raw_sort = self.request.GET.get("sort")
        self.sort = raw_sort if raw_sort in {"latest", "active", "top"} else "latest"
        queryset = readable_threads(self.request.user).filter(is_bounty=self.is_bounty).select_related("author").annotate(
            reply_count=Count("replies", distinct=True),
            vote_score=_thread_vote_score_subquery(),
        )
        if self.query:
            queryset = queryset.filter(thread_matches(self.query))
        if self.sort == "active":
            return queryset.order_by("-reply_count", "-created_at", "-pk")
        if self.sort == "top":
            return queryset.order_by("-vote_score", "-created_at", "-pk")
        return queryset.order_by("-created_at", "-pk")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        threads = list(context["thread_list"])
        user = self.request.user
        user_votes = (
            dict(
                ThreadVote.objects.filter(user=user, thread__in=threads).values_list("thread_id", "value")
            )
            if user.is_authenticated and threads
            else {}
        )
        for thread in threads:
            thread.excerpt = markdown_excerpt(thread.body) if thread.body_format == BodyFormat.MARKDOWN else thread.body
            thread.user_vote = user_votes.get(thread.pk, 0)
        query_params = self.request.GET.copy()
        query_params.pop("page", None)
        context["query"] = self.query
        context["sort"] = self.sort
        context["is_bounty"] = self.is_bounty
        context["query_string"] = query_params.urlencode()
        return context


class BountyList(ThreadList):
    is_bounty = True


def thread_content(thread):
    if thread.body_format == BodyFormat.MARKDOWN:
        return render_markdown_with_toc(thread.body, namespace=f"topik-{thread.pk}")
    return "", []


class ThreadDetail(DetailView):
    slug_field = "public_id"
    slug_url_kwarg = "public_id"
    def get_queryset(self):
        return (
            readable_threads(self.request.user)
            .select_related("author", "note", "note__author", "note__course", "note_file")
            .prefetch_related("note__tags")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        replies = (
            self.object.replies.select_related("author")
            .annotate(vote_score=Coalesce(Sum("votes__value"), 0))
            .order_by("created_at", "pk")
        )
        page = Paginator(replies, THREAD_REPLIES_PER_PAGE).get_page(self.request.GET.get("page"))
        page_replies = list(page)
        reply_votes = (
            dict(
                ReplyVote.objects.filter(user=user, reply__in=page_replies).values_list("reply_id", "value")
            )
            if user.is_authenticated and page_replies
            else {}
        )
        thread_body, headings = thread_content(self.object)
        if thread_body:
            thread_body = resolve_note_transclusions(
                thread_body, self.request.user, namespace_prefix=f"topik-{self.object.pk}-semat"
            )
        for reply in page_replies:
            if reply.body_format == BodyFormat.MARKDOWN:
                reply.rendered_body = resolve_note_transclusions(
                    render_markdown(reply.body, namespace=f"balasan-{reply.pk}"),
                    self.request.user,
                    namespace_prefix=f"balasan-{reply.pk}-semat",
                )
            reply.user_vote = reply_votes.get(reply.pk, 0)
        sections, general = heading_discussions(headings, page_replies)
        thread_vote_score = self.object.votes.aggregate(total=Coalesce(Sum("value"), 0))["total"]
        thread_user_vote = (
            ThreadVote.objects.filter(thread=self.object, user=user).values_list("value", flat=True).first() or 0
            if user.is_authenticated
            else 0
        )
        context.update({
            "page_obj": page,
            "thread_body": thread_body,
            "headings": headings,
            "inline_sections": sections,
            "general_replies": general,
            "thread_vote_score": thread_vote_score,
            "thread_user_vote": thread_user_vote,
            "can_reply": not self.object.heading_anchor or self.object.note.status == StudyPost.Status.PUBLISHED,
        })
        if self.object.is_bounty:
            user = self.request.user
            context["submissions"] = self.object.submissions.filter(
                note__status=StudyPost.Status.PUBLISHED,
            ).select_related("note__author")
            if user.is_authenticated:
                context["can_review_bounty"] = user.pk == self.object.author_id or user.is_staff
                context["submission_form"] = BountySubmissionForm(thread=self.object, user=user)
        return context


class DiscussionEditor(LoginRequiredMixin):
    template_name = "forums/entry_form.html"
    http_method_names = ["get", "post", "head", "options"]

    @transaction.atomic
    def form_valid(self, form):
        response = super().form_valid(form)
        claim_forum_images(self.object, self.request.user)
        return response


class OwnEntry(LoginRequiredMixin):
    slug_field = "public_id"
    slug_url_kwarg = "public_id"
    http_method_names = ["get", "post", "head", "options"]

    def get_object(self, queryset=None):
        entry = super().get_object(queryset)
        thread = entry if isinstance(entry, Thread) else entry.thread
        if not can_read_thread(self.request.user, thread):
            raise Http404
        if entry.author_id != self.request.user.pk and not self.request.user.is_staff:
            raise PermissionDenied
        return entry


class ThreadCreate(DiscussionEditor, CreateView):
    form_class = ThreadForm
    extra_context = {"heading": "Buat topik"}

    def get_initial(self):
        initial = super().get_initial()
        initial["is_bounty"] = self.request.GET.get("bounty") == "1"
        return initial

    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)


class SectionThreadCreate(DiscussionEditor, CreateView):
    form_class = ThreadForm
    extra_context = {"heading": "Buat topik bagian"}

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.note = get_object_or_404(StudyPost, public_id=kwargs["public_id"], status=StudyPost.Status.PUBLISHED)
            self.article_heading, self.fingerprint = self.get_heading(self.note)
        return super().dispatch(request, *args, **kwargs)

    def get_heading(self, note):
        headings = article_headings(note)
        heading = next((item for item in headings if item["anchor"] == self.kwargs["heading_anchor"]), None)
        if heading is None:
            raise Http404
        return heading, heading_fingerprint(note.content, headings, heading)

    def get_form_kwargs(self):
        return super().get_form_kwargs() | {"section_thread": True}

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs) | {
            "section_note": self.note, "article_heading": self.article_heading,
            "section_revision": self.request.POST.get("section_revision", self.note.updated_at.isoformat()),
        }

    @transaction.atomic
    def form_valid(self, form):
        note = get_object_or_404(StudyPost.objects.select_for_update(), pk=self.note.pk, status=StudyPost.Status.PUBLISHED)
        if self.request.POST.get("section_revision") != note.updated_at.isoformat() or self.fingerprint is None:
            form.add_error(None, "Bagian artikel berubah atau tidak dapat dikenali. Buka kembali artikel.")
            return self.form_invalid(form)
        thread = form.instance
        thread.author = self.request.user
        thread.note = note
        thread.heading_anchor = self.article_heading["anchor"]
        thread.heading_title = self.article_heading["title"]
        thread.heading_fingerprint = self.fingerprint
        response = super().form_valid(form)
        if note.author_id != self.request.user.pk:
            Notification.objects.create(
                user=note.author, note=note, message="Topik baru dibuka pada bagian artikelmu.",
                target_url=f"{note.get_absolute_url()}#topik-{thread.public_id}",
            )
        return response


@login_required
@require_POST
@transaction.atomic
def create_pdf_thread(request, public_id):
    note = get_object_or_404(
        StudyPost.objects.select_for_update(),
        public_id=public_id,
        status=StudyPost.Status.PUBLISHED,
        post_type=StudyPost.PostType.PDF,
    )
    form = PdfPartThreadForm(request.POST, note=note)
    if not form.is_valid():
        messages.error(request, "Diskusi bagian PDF belum terkirim. Periksa halaman, judul, dan isi diskusi.")
        return redirect(note)

    thread = form.save(commit=False)
    thread.author = request.user
    thread.note = note
    if thread.note_file_id is None:
        thread.note_file = note.files.first()
    thread.pdf_part = form.cleaned_data["pdf_part"].strip()
    thread.body_format = BodyFormat.MARKDOWN
    thread.save()

    params = f"?page={thread.pdf_page}"
    if thread.note_file_id:
        params = f"?file={thread.note_file.public_id}&page={thread.pdf_page}"
    target_url = f"{note.get_absolute_url()}{params}#topik-{thread.public_id}"

    if note.author_id != request.user.pk:
        Notification.objects.create(
            user=note.author,
            note=note,
            message=f"{request.user.get_username()} membuka diskusi pada halaman {thread.pdf_page} PDF-mu.",
            target_url=target_url,
        )
    messages.success(request, f"Diskusi untuk halaman {thread.pdf_page} berhasil ditambahkan.")
    return redirect(target_url)


@login_required
@require_POST
@transaction.atomic
def create_code_line_thread(request, public_id):
    note = get_object_or_404(
        StudyPost.objects.select_for_update(),
        public_id=public_id,
        status=StudyPost.Status.PUBLISHED,
    )
    if not has_markdown_sections(note):
        raise Http404

    code_blocks = article_code_blocks(note)
    form = CodeLineThreadForm(request.POST, code_blocks=code_blocks)
    if not form.is_valid() or form.selected_block is None:
        messages.error(request, "Diskusi baris kode belum terkirim. Periksa rentang baris, judul, dan isi.")
        return redirect(note)

    block = form.selected_block
    line_start = form.cleaned_data["code_line_start"]
    line_end = form.cleaned_data["code_line_end"]

    thread = form.save(commit=False)
    thread.author = request.user
    thread.note = note
    thread.heading_title = block["heading_title"]
    thread.code_block_index = block["index"]
    thread.code_line_start = line_start
    thread.code_line_end = line_end
    thread.code_excerpt = code_block_excerpt(block, line_start, line_end)
    thread.code_block_fingerprint = block["fingerprint"]
    thread.body_format = BodyFormat.MARKDOWN
    thread.save()

    target_url = f"{note.get_absolute_url()}#topik-{thread.public_id}"
    if note.author_id != request.user.pk:
        Notification.objects.create(
            user=note.author,
            note=note,
            message=f"{request.user.get_username()} mengomentari {thread.code_line_label.lower()} kode pada artikelmu.",
            target_url=target_url,
        )
    messages.success(request, f"Diskusi untuk {thread.code_line_label.lower()} berhasil ditambahkan.")
    return redirect(target_url)


class ThreadUpdate(OwnEntry, DiscussionEditor, UpdateView):
    model = Thread
    form_class = ThreadForm
    template_name = DiscussionEditor.template_name
    extra_context = {"heading": "Edit topik"}


@never_cache
@login_required
@require_safe
def search_related_notes(request):
    query = request.GET.get("q", "").strip()[:100]
    if query:
        results = LINKABLE_NOTES.filter(title__icontains=query).order_by("title", "public_id")
    else:
        results = LINKABLE_NOTES.order_by("-updated_at", "public_id")
    return JsonResponse({"results": list(results.values("public_id", "title")[:10])})


class ThreadDelete(OwnEntry, DeleteView):
    model = Thread
    template_name = "forums/entry_confirm_delete.html"
    success_url = reverse_lazy("forums:list")


class ReplyCreate(DiscussionEditor, CreateView):
    form_class = ReplyForm
    extra_context = {"heading": "Tulis balasan"}

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.thread = get_object_or_404(
                readable_threads(request.user).select_related("note", "note_file"),
                public_id=kwargs["public_id"],
            )
            if self.thread.is_note_discussion and self.thread.note.status != StudyPost.Status.PUBLISHED:
                raise Http404
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["reply_thread"] = self.thread
        context["article_inline_reply"] = (
            self.request.POST.get("article_inline_reply") == "1"
            and self.thread.is_note_discussion
        )
        anchor = self.request.POST.get("heading") if self.request.method == "POST" else self.request.GET.get("bagian")
        if anchor:
            _, headings = thread_content(self.thread)
            context["reply_heading"] = next((item for item in headings if item["anchor"] == anchor), None)
        return context

    @transaction.atomic
    def form_valid(self, form):
        if self.thread.is_note_discussion:
            get_object_or_404(StudyPost.objects.select_for_update(), pk=self.thread.note_id, status=StudyPost.Status.PUBLISHED)
        form.instance.author = self.request.user
        form.instance.thread = self.thread
        anchor = self.request.POST.get("heading")
        if anchor:
            _, headings = thread_content(self.thread)
            heading = next((item for item in headings if item["anchor"] == anchor), None)
            if heading is None:
                form.add_error(None, "Bagian topik ini sudah berubah. Balasan bisa dikirim sebagai balasan umum.")
                return self.form_invalid(form)
            form.instance.heading_anchor = heading["anchor"]
            form.instance.heading_title = heading["title"]
        response = super().form_valid(form)
        if self.thread.author_id != self.request.user.id:
            Notification.objects.create(
                user=self.thread.author,
                note=self.thread.note if self.thread.is_note_discussion else None,
                message=("Ada balasan baru pada topik bagianmu." if self.thread.is_note_discussion else
                         f"{self.request.user.get_username()} membalas topikmu: {self.thread.title[:80]}."),
                target_url=self.thread_reply_url(),
            )
        return response

    def get_success_url(self):
        if self.thread.is_note_discussion and self.request.POST.get("article_inline_reply") == "1":
            if self.thread.pdf_page is not None:
                params = f"?page={self.thread.pdf_page}"
                if self.thread.note_file_id:
                    params = f"?file={self.thread.note_file.public_id}&page={self.thread.pdf_page}"
                return f"{self.thread.note.get_absolute_url()}{params}#topik-{self.thread.public_id}"
            return f"{self.thread.note.get_absolute_url()}#topik-{self.thread.public_id}"
        return self.thread_reply_url()

    def thread_reply_url(self):
        url = self.thread.get_absolute_url()
        if self.object.heading_anchor:
            count = self.thread.replies.filter(
                Q(created_at__lt=self.object.created_at)
                | Q(created_at=self.object.created_at, pk__lte=self.object.pk)
            ).count()
            page = (count - 1) // THREAD_REPLIES_PER_PAGE + 1
            return f"{url}?page={page}#diskusi-{self.object.heading_anchor}"
        return url


class ReplyUpdate(OwnEntry, DiscussionEditor, UpdateView):
    model = Reply
    form_class = ReplyForm
    template_name = DiscussionEditor.template_name
    extra_context = {"heading": "Edit balasan"}


class ReplyDelete(OwnEntry, DeleteView):
    model = Reply
    template_name = "forums/entry_confirm_delete.html"

    def get_success_url(self):
        return self.object.get_absolute_url()


@login_required
@require_POST
@transaction.atomic
def submit_bounty_note(request, public_id):
    thread = get_object_or_404(Thread.objects.select_for_update(), is_bounty=True, public_id=public_id)
    form = BountySubmissionForm(request.POST, thread=thread, user=request.user)
    if form.is_valid():
        submission, created = BountySubmission.objects.get_or_create(
            thread=thread, note=form.cleaned_data["note"]
        )
        if created and thread.author_id != request.user.id:
            Notification.objects.create(
                user=thread.author,
                note=submission.note,
                message=f"{request.user.get_username()} mengirim catatan untuk bountymu: {thread.title[:80]}.",
                target_url=f"{thread.get_absolute_url()}#bounty",
            )
        messages.success(request, "Catatan dikirim untuk bounty.")
    else:
        messages.error(request, "Pilih catatan publik milikmu yang belum dikirim.")
    return redirect(f"{thread.get_absolute_url()}#bounty")


@login_required
@require_http_methods(["GET", "POST", "HEAD"])
def review_bounty_note(request, public_id, submission_id):
    submission = get_object_or_404(
        BountySubmission.objects.select_related("thread", "note"),
        thread__is_bounty=True,
        note__status=StudyPost.Status.PUBLISHED,
        public_id=submission_id,
        thread__public_id=public_id,
    )
    if request.user.pk != submission.thread.author_id and not request.user.is_staff:
        raise PermissionDenied
    form = BountyReviewForm(request.POST if request.method == "POST" else None, instance=submission)
    if request.method == "POST" and form.is_valid():
        form.save()
        if submission.note.author_id != request.user.id:
            Notification.objects.create(
                user=submission.note.author,
                note=submission.note,
                message=f"Kiriman bountymu untuk {submission.thread.title[:80]} {submission.get_status_display().lower()}.",
                target_url=f"{submission.thread.get_absolute_url()}#bounty",
            )
        messages.success(request, "Penilaian bounty disimpan.")
        return redirect(f"{submission.thread.get_absolute_url()}#bounty")
    return render(request, "forums/bounty_review.html", {"submission": submission, "form": form})


def _apply_vote(model, lookup, user, raw_value):
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return None
    if value not in (VoteValue.UP, VoteValue.DOWN):
        return None

    with transaction.atomic():
        existing = model.objects.select_for_update().filter(**lookup, user=user).first()
        if existing and existing.value == value:
            existing.delete()
            current_vote = 0
        elif existing:
            existing.value = value
            existing.save(update_fields=["value", "updated_at"])
            current_vote = value
        else:
            model.objects.create(**lookup, user=user, value=value)
            current_vote = value
        score = model.objects.filter(**lookup).aggregate(total=Coalesce(Sum("value"), 0))["total"]
    return current_vote, score


def _vote_response(request, current_vote, score, fallback_url):
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"score": score, "user_vote": current_vote})
    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(next_url)
    return redirect(fallback_url)


@login_required
@require_POST
def vote_thread(request, public_id):
    thread = get_object_or_404(readable_threads(request.user), public_id=public_id)
    result = _apply_vote(ThreadVote, {"thread": thread}, request.user, request.POST.get("value"))
    if result is None:
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"error": "Nilai vote tidak valid."}, status=400)
        return HttpResponse(status=400)
    current_vote, score = result
    return _vote_response(request, current_vote, score, thread.get_absolute_url())


@login_required
@require_POST
def vote_reply(request, public_id):
    reply = get_object_or_404(Reply.objects.select_related("thread__note"), public_id=public_id)
    if not can_read_thread(request.user, reply.thread):
        raise Http404
    result = _apply_vote(ReplyVote, {"reply": reply}, request.user, request.POST.get("value"))
    if result is None:
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"error": "Nilai vote tidak valid."}, status=400)
        return HttpResponse(status=400)
    current_vote, score = result
    return _vote_response(
        request, current_vote, score, f"{reply.thread.get_absolute_url()}#balasan-{reply.pk}"
    )
