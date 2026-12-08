from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import ReplyForm, ThreadForm
from .models import Reply, Thread


class ThreadList(ListView):
    queryset = Thread.objects.select_related("author")
    paginate_by = 20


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
