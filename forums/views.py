from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from articles.models import Notification, StudyPost

from .forms import CommentForm
from .models import Comment


def _skip_note_view_after_comment(request, note):
    if note.status == StudyPost.Status.PUBLISHED:
        request.session[f"catetpacil_skip_view_{note.pk}"] = True


@login_required
@require_POST
def add_comment(request, pk):
    note = get_object_or_404(StudyPost, pk=pk)
    if note.status != StudyPost.Status.PUBLISHED and note.author_id != request.user.id:
        return redirect("articles:list")

    form = CommentForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Komentar belum terkirim. Periksa isi komentarmu.")
        _skip_note_view_after_comment(request, note)
        return redirect("articles:detail", pk=note.pk)

    parent_id = request.POST.get("parent", "").strip()
    parent = None
    if parent_id.isdigit():
        parent = Comment.objects.filter(note=note, pk=parent_id).first()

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
