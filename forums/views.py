from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_http_methods, require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from articles.models import Notification, StudyPost

from .forms import CommentForm, ReplyForm, ThreadForm
from .models import Comment, Reply, Thread


def _skip_note_view_after_comment(request, note):
    if note.status == StudyPost.Status.PUBLISHED:
        request.session[f"catetpacil_skip_view_{note.pk}"] = True


@login_required
@require_POST
def add_comment(request, pk):
    note = get_object_or_404(StudyPost, pk=pk)
    if note.status != StudyPost.Status.PUBLISHED:
        raise Http404

    form = CommentForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Komentar belum terkirim. Periksa isi komentarmu.")
        _skip_note_view_after_comment(request, note)
        return redirect("articles:detail", pk=note.pk)

    parent_id = request.POST.get("parent", "").strip()
    parent = None
    if parent_id:
        try:
            parent = note.comments.get(pk=int(parent_id), parent__isnull=True)
        except (ValueError, Comment.DoesNotExist):
            raise Http404 from None

    comment = form.save(commit=False)
    comment.author = request.user
    comment.note = note
    comment.parent = parent
    comment.save()

    if note.author_id != request.user.id:
        Notification.objects.create(
            user=note.author,
            note=note,
            message=f"{request.user.get_username()} mengomentari catatanmu.",
        )
    messages.success(request, "Komentarmu berhasil dikirim.")
    _skip_note_view_after_comment(request, note)
    return redirect("articles:detail", pk=note.pk)


@login_required
@require_http_methods(["GET", "POST", "HEAD"])
def edit_comment(request, pk, comment_id):
    comment = editable_comment(request, pk, comment_id)
    form = CommentForm(request.POST if request.method == "POST" else None, instance=comment)
    if request.method == "POST" and form.is_valid():
        form.save()
        _skip_note_view_after_comment(request, comment.note)
        return redirect("articles:detail", pk=pk)
    return render(request, "forums/comment_form.html", {"comment": comment, "form": form})


@login_required
@require_http_methods(["GET", "POST", "HEAD"])
def delete_comment(request, pk, comment_id):
    comment = editable_comment(request, pk, comment_id)
    if request.method == "POST":
        comment.delete()
        _skip_note_view_after_comment(request, comment.note)
        return redirect("articles:detail", pk=pk)
    return render(request, "forums/comment_form.html", {"comment": comment})


def editable_comment(request, pk, comment_id):
    comment = get_object_or_404(Comment.objects.select_related("note"), pk=comment_id, note_id=pk)
    if request.user.pk != comment.author_id and not request.user.is_staff:
        raise PermissionDenied
    return comment


class ThreadList(ListView):
    paginate_by = 20

    def get_queryset(self):
        self.query = self.request.GET.get("q", "").strip()[:100]
        self.sort = "active" if self.request.GET.get("sort") == "active" else "latest"
        queryset = Thread.objects.select_related("author").annotate(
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
        query_params = self.request.GET.copy()
        query_params.pop("page", None)
        context["query"] = self.query
        context["sort"] = self.sort
        context["query_string"] = query_params.urlencode()
        return context


class ThreadDetail(DetailView):
    queryset = Thread.objects.select_related("author", "note")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        replies = self.object.replies.select_related("author")
        context["page_obj"] = Paginator(replies, 30).get_page(self.request.GET.get("page"))
        return context


class DiscussionEditor(LoginRequiredMixin):
    template_name = "forums/entry_form.html"
    http_method_names = ["get", "post", "head", "options"]


class OwnEntry(LoginRequiredMixin):
    http_method_names = ["get", "post", "head", "options"]

    def get_object(self, queryset=None):
        entry = super().get_object(queryset)
        if entry.author_id != self.request.user.pk and not self.request.user.is_staff:
            raise PermissionDenied
        return entry


class ThreadCreate(DiscussionEditor, CreateView):
    form_class = ThreadForm
    extra_context = {"heading": "Buat topik"}

    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)


class ThreadUpdate(OwnEntry, UpdateView):
    model = Thread
    form_class = ThreadForm
    template_name = DiscussionEditor.template_name
    extra_context = {"heading": "Edit topik"}


class ThreadDelete(OwnEntry, DeleteView):
    model = Thread
    template_name = "forums/entry_confirm_delete.html"
    success_url = reverse_lazy("forums:list")


class ReplyCreate(DiscussionEditor, CreateView):
    form_class = ReplyForm
    extra_context = {"heading": "Tulis balasan"}

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.thread = get_object_or_404(Thread, pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.author = self.request.user
        form.instance.thread = self.thread
        return super().form_valid(form)


class ReplyUpdate(OwnEntry, UpdateView):
    model = Reply
    form_class = ReplyForm
    template_name = DiscussionEditor.template_name
    extra_context = {"heading": "Edit balasan"}


class ReplyDelete(OwnEntry, DeleteView):
    model = Reply
    template_name = "forums/entry_confirm_delete.html"

    def get_success_url(self):
        return self.object.get_absolute_url()
