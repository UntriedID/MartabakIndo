from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, F, Q, Sum
from django.http import FileResponse, Http404
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_POST

from .forms import (
    CollectionForm,
    CommentForm,
    RatingForm,
    ReportForm,
    StudyPostForm,
)
from .models import (
    Bookmark,
    Collection,
    CollectionItem,
    Comment,
    Course,
    Notification,
    NoteFile,
    Rating,
    Report,
    Semester,
    StudyPost,
    Tag,
)

def home(request):
    published = StudyPost.objects.filter(status=StudyPost.Status.PUBLISHED)
    latest = (
        published.select_related("author", "course", "semester")
        .annotate(rating_average=Avg("ratings__value"))
        .order_by("-created_at")[:6]
    )
    return render(
        request,
        "articles/home.html",
        {
            "latest": latest,
        },
    )


def explore(request):
    posts = (
        StudyPost.objects.filter(status=StudyPost.Status.PUBLISHED)
        .select_related("author", "course", "semester")
        .prefetch_related("files", "tags")
        .annotate(rating_average=Avg("ratings__value"), rating_count=Count("ratings"))
    )
    query = request.GET.get("q", "").strip()
    semester_values = [
        value
        for value in request.GET.getlist("semester")
        if value.isdigit() and 1 <= int(value) <= 8
    ]
    major = request.GET.get("major", "")
    if major not in dict(StudyPost.Major.choices):
        major = ""
    post_type = request.GET.get("type", "")
    academic_year = request.GET.get("year", "").strip()
    minimum_rating = request.GET.get("rating", "")
    sort = request.GET.get("sort", "latest")

    if query:
        posts = posts.filter(
            Q(title__icontains=query)
            | Q(summary__icontains=query)
            | Q(content__icontains=query)
            | Q(subject__icontains=query)
            | Q(course__name__icontains=query)
            | Q(tags__name__icontains=query)
        )
    if semester_values:
        posts = posts.filter(semester__number__in=semester_values)
    if major:
        posts = posts.filter(major=major)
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
    query_params.pop("course", None)
    query_params.pop("lecturer", None)
    search_suggestions = list(
        posts.order_by("title").values_list("title", flat=True).distinct()[:12]
    )
    search_suggestions += list(
        Course.objects.order_by("name").values_list("name", flat=True).distinct()[:12]
    )
    search_suggestions += list(
        Tag.objects.order_by("name").values_list("name", flat=True)[:12]
    )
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
            "semesters": Semester.objects.all(),
            "selected_semesters": semester_values,
            "majors": StudyPost.Major.choices,
            "selected_major": major,
            "post_types": StudyPost.PostType.choices,
            "selected_type": post_type,
            "academic_year": academic_year,
            "minimum_rating": minimum_rating,
            "rating_options": (1, 2, 3, 4, 5),
            "sort": sort,
            "saved_ids": saved_ids,
            "query_string": query_params.urlencode(),
            "search_suggestions": search_suggestions,
        },
    )


@login_required
def dashboard(request):
    tab = request.GET.get("tab", "mine")
    mine = (
        StudyPost.objects.filter(author=request.user)
        .select_related("course", "semester")
        .annotate(rating_average=Avg("ratings__value"))
    )
    posts = mine
    if tab == "drafts":
        posts = mine.filter(status=StudyPost.Status.DRAFT)
    elif tab == "saved":
        posts = StudyPost.objects.filter(
            bookmarks__user=request.user, status=StudyPost.Status.PUBLISHED
        ).select_related("author", "course", "semester").annotate(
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
    notifications = request.user.notifications.filter(is_read=False)[:5]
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
        "notifications": notifications,
    }
    return render(request, "articles/dashboard.html", context)


@login_required
def create_post(request):
    if request.method == "POST":
        form = StudyPostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.subject = post.course.name if post.course else ""
            post.status = (
                StudyPost.Status.PUBLISHED
                if request.POST.get("action") == "publish"
                else StudyPost.Status.DRAFT
            )
            post.save()
            _save_tags(post, form.cleaned_data.get("tags_text", ""))
            _save_uploaded_files(post, form.cleaned_data.get("files", []))
            messages.success(request, "Catatanmu berhasil disimpan.")
            return redirect("articles:dashboard")
    else:
        form = StudyPostForm()
    return render(
        request,
        "articles/upload_wizard.html",
        {"form": form, "page_title": "Upload catatan"},
    )


@login_required
def edit_post(request, pk):
    post = get_object_or_404(StudyPost, pk=pk, author=request.user)
    if request.method == "POST":
        form = StudyPostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            post = form.save(commit=False)
            post.subject = post.course.name if post.course else ""
            post.status = (
                StudyPost.Status.PUBLISHED
                if request.POST.get("action") == "publish"
                else StudyPost.Status.DRAFT
            )
            post.save()
            _save_tags(post, form.cleaned_data.get("tags_text", ""))
            _save_uploaded_files(post, form.cleaned_data.get("files", []))
            messages.success(request, "Perubahan berhasil disimpan.")
            return redirect("articles:dashboard")
    else:
        form = StudyPostForm(instance=post)
    return render(
        request,
        "articles/upload_wizard.html",
        {"form": form, "post": post, "page_title": "Edit catatan"},
    )


@login_required
@require_POST
def autosave_post(request, pk):
    post = get_object_or_404(StudyPost, pk=pk, author=request.user)
    if post.status != StudyPost.Status.DRAFT:
        return JsonResponse({"saved": False, "message": "Simpan sebagai draf untuk autosave."}, status=409)
    title = request.POST.get("title", "").strip()
    content = request.POST.get("content", "")
    summary = request.POST.get("summary", "").strip()
    if not title:
        return JsonResponse({"saved": False, "message": "Isi judul terlebih dahulu."}, status=400)
    post.title = title[:200]
    post.content = content
    post.summary = summary[:280]
    post.save(update_fields=("title", "content", "summary", "updated_at"))
    return JsonResponse({"saved": True, "updated": post.updated_at.strftime("%H:%M")})


def _save_tags(post, raw_tags):
    tags = []
    for value in raw_tags.split(","):
        name = value.strip()[:40]
        slug = slugify(name)
        if name and slug:
            tag, _ = Tag.objects.get_or_create(slug=slug, defaults={"name": name})
            tags.append(tag)
    post.tags.set(tags)


def _save_uploaded_files(post, uploads):
    for position, upload in enumerate(uploads, start=post.files.count()):
        NoteFile.objects.create(
            note=post,
            file=upload,
            original_name=Path(upload.name).name[:255],
            position=position,
        )


def post_detail(request, pk):
    note = get_object_or_404(StudyPost.objects.select_related("author", "course", "semester"), pk=pk)
    is_owner = request.user.is_authenticated and note.author_id == request.user.id
    if note.status != StudyPost.Status.PUBLISHED and not is_owner:
        raise Http404
    if note.status == StudyPost.Status.PUBLISHED:
        StudyPost.objects.filter(pk=note.pk).update(view_count=F("view_count") + 1)
        note.refresh_from_db(fields=("view_count",))

    if request.method == "POST":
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
            return redirect("articles:detail", pk=note.pk)
        if action == "rate":
            form = RatingForm(request.POST)
            if form.is_valid():
                Rating.objects.update_or_create(
                    note=note,
                    author=request.user,
                    defaults={"value": form.cleaned_data["value"]},
                )
                if note.author_id != request.user.id:
                    Notification.objects.create(
                        user=note.author,
                        note=note,
                        message=f"{request.user.get_username()} memberi nilai pada catatanmu.",
                    )
                messages.success(request, "Nilaimu berhasil disimpan.")
                return redirect("articles:detail", pk=note.pk)
        elif action == "comment":
            form = CommentForm(request.POST)
            parent_id = request.POST.get("parent")
            parent = Comment.objects.filter(note=note, pk=parent_id).first() if parent_id else None
            if form.is_valid():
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
                return redirect("articles:detail", pk=note.pk)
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
                return redirect("articles:detail", pk=note.pk)
        elif action == "collection":
            collection_id = request.POST.get("collection")
            collection = get_object_or_404(
                Collection, pk=collection_id, user=request.user
            )
            CollectionItem.objects.get_or_create(collection=collection, note=note)
            messages.success(request, f"Catatan ditambahkan ke {collection.name}.")
            return redirect("articles:detail", pk=note.pk)
        messages.error(request, "Periksa isian formulir lalu coba lagi.")

    is_saved = request.user.is_authenticated and Bookmark.objects.filter(
        note=note, user=request.user
    ).exists()
    existing_rating = (
        Rating.objects.filter(note=note, author=request.user).first()
        if request.user.is_authenticated
        else None
    )
    related = (
        StudyPost.objects.filter(
            status=StudyPost.Status.PUBLISHED, semester=note.semester
        )
        .exclude(pk=note.pk)
        .select_related("author", "course", "semester")
        .annotate(rating_average=Avg("ratings__value"))[:4]
        if note.semester_id
        else StudyPost.objects.filter(status=StudyPost.Status.PUBLISHED)
        .exclude(pk=note.pk)
        .select_related("author", "course", "semester")
        .annotate(rating_average=Avg("ratings__value"))[:4]
    )
    context = {
        "post": note,
        "files": note.files.all(),
        "comments": note.comments.filter(parent__isnull=True).select_related("author").prefetch_related("replies__author"),
        "comment_form": CommentForm(),
        "rating_form": RatingForm(instance=existing_rating),
        "report_form": ReportForm(),
        "is_saved": is_saved,
        "collections": request.user.note_collections.all() if request.user.is_authenticated else [],
        "related": related,
        "rating_average": note.average_rating,
        "rating_count": note.ratings.count(),
    }
    return render(request, "articles/detail.html", context)


def _can_read_note(request, note):
    return note.status == StudyPost.Status.PUBLISHED or (
        request.user.is_authenticated and note.author_id == request.user.id
    )


@xframe_options_sameorigin
def preview_file(request, pk, file_id):
    note = get_object_or_404(StudyPost, pk=pk)
    if not _can_read_note(request, note):
        raise Http404
    note_file = get_object_or_404(NoteFile, pk=file_id, note=note)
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
def download_file(request, pk, file_id):
    note = get_object_or_404(StudyPost, pk=pk)
    if not _can_read_note(request, note):
        raise Http404
    note_file = get_object_or_404(NoteFile, pk=file_id, note=note)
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
def delete_post(request, pk):
    post = get_object_or_404(StudyPost, pk=pk, author=request.user)
    if request.method == "POST":
        post.delete()
        messages.success(request, "Catatan berhasil dihapus.")
        return redirect("articles:dashboard")
    return render(request, "articles/post_confirm_delete.html", {"post": post})


@login_required
def create_collection(request):
    if request.method == "POST":
        form = CollectionForm(request.POST)
        if form.is_valid():
            collection = form.save(commit=False)
            collection.user = request.user
            collection.save()
            messages.success(request, "Folder koleksi dibuat.")
            return redirect("/dashboard/?tab=collections")
        messages.error(request, "Nama folder belum valid. Coba gunakan nama lain.")
    return redirect("/dashboard/?tab=collections")


@login_required
def collection_detail(request, pk):
    collection = get_object_or_404(
        Collection.objects.prefetch_related("notes__author", "notes__course"),
        pk=pk,
        user=request.user,
    )
    notes = (
        collection.notes.filter(status=StudyPost.Status.PUBLISHED)
        .select_related("author", "course", "semester")
        .annotate(rating_average=Avg("ratings__value"))
    )
    return render(
        request,
        "articles/collection_detail.html",
        {"collection": collection, "notes": notes},
    )
