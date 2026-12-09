from uuid import UUID

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from articles.markdown import markdown_excerpt, render_markdown, render_markdown_with_toc
from articles.models import Notification, StudyPost

from .discussions import heading_discussions
from .forms import LINKABLE_NOTES, BountyReviewForm, BountySubmissionForm, CommentForm, ReplyForm, ThreadForm
from .images import claim_forum_images
from .models import BodyFormat, BountySubmission, Comment, Reply, Thread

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

    comment = form.save(commit=False)
    comment.author = request.user
    comment.note = note
    comment.parent = parent
    heading_anchor = request.POST.get("heading", "")
    if heading_anchor and parent is None:
        headings = []
        if note.post_type == StudyPost.PostType.ARTICLE and note.content_format == StudyPost.ContentFormat.MARKDOWN:
            _, headings = render_markdown_with_toc(note.content)
        heading = next((item for item in headings if item["anchor"] == heading_anchor), None)
        if heading is None:
            messages.error(request, "Bagian catatan ini sudah berubah. Pilih bagian yang masih tersedia.")
            return redirect(note)
        comment.heading_anchor = heading["anchor"]
        comment.heading_title = heading["title"]
    comment.save()

    target_url = (
        f"{note.get_absolute_url()}#diskusi-{comment.heading_anchor}"
        if comment.heading_anchor
        else f"{note.get_absolute_url()}#diskusi"
    )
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
    if comment.heading_anchor:
        return redirect(f"{note.get_absolute_url()}#diskusi-{comment.heading_anchor}")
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
    if request.user.pk != comment.author_id and not request.user.is_staff:
        raise PermissionDenied
    return comment


class ThreadList(ListView):
    paginate_by = 20
    is_bounty = False

    def get_queryset(self):
        self.query = self.request.GET.get("q", "").strip()[:100]
        self.sort = "active" if self.request.GET.get("sort") == "active" else "latest"
        queryset = Thread.objects.filter(is_bounty=self.is_bounty).select_related("author").annotate(
            reply_count=Count("replies")
        )
        if self.query:
            queryset = queryset.filter(
                Q(title__icontains=self.query) | Q(body__icontains=self.query)
            )
        if self.sort == "active":
            return queryset.order_by("-reply_count", "-created_at", "-pk")
        return queryset.order_by("-created_at", "-pk")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        for thread in context["thread_list"]:
            thread.excerpt = markdown_excerpt(thread.body) if thread.body_format == BodyFormat.MARKDOWN else thread.body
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
    queryset = Thread.objects.select_related("author", "note")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        replies = self.object.replies.select_related("author")
        page = Paginator(replies, THREAD_REPLIES_PER_PAGE).get_page(self.request.GET.get("page"))
        thread_body, headings = thread_content(self.object)
        for reply in page:
            if reply.body_format == BodyFormat.MARKDOWN:
                reply.rendered_body = render_markdown(reply.body, namespace=f"balasan-{reply.pk}")
        sections, general = heading_discussions(headings, page)
        context.update({
            "page_obj": page,
            "thread_body": thread_body,
            "headings": headings,
            "inline_sections": sections,
            "general_replies": general,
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
            self.thread = get_object_or_404(Thread, public_id=kwargs["public_id"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["reply_thread"] = self.thread
        anchor = self.request.POST.get("heading") if self.request.method == "POST" else self.request.GET.get("bagian")
        if anchor:
            _, headings = thread_content(self.thread)
            context["reply_heading"] = next((item for item in headings if item["anchor"] == anchor), None)
        return context

    def form_valid(self, form):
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
                message=f"{self.request.user.get_username()} membalas topikmu: {self.thread.title[:80]}.",
                target_url=self.get_success_url(),
            )
        return response

    def get_success_url(self):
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
