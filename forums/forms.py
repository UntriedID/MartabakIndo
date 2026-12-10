from django import forms

from articles.models import NoteFile, StudyPost

from .models import BountySubmission, Comment, Reply, Thread


MARKDOWN_BODY = {"class": "field", "data-editor-source": ""}
LINKABLE_NOTES = StudyPost.objects.filter(status=StudyPost.Status.PUBLISHED)


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ("body",)
        labels = {"body": "Komentar"}
        widgets = {
            "body": forms.Textarea(
                attrs={
                    "class": "field",
                    "rows": 3,
                    "placeholder": "Tulis komentar yang sopan (mendukung LaTeX sebaris $...$)",
                    "data-inline-latex-preview": "multiline",
                }
            )
        }


class ThreadForm(forms.ModelForm):
    note = forms.ModelChoiceField(
        queryset=LINKABLE_NOTES.only("public_id", "title"),
        to_field_name="public_id",
        label="Catatan terkait",
        required=False,
        widget=forms.HiddenInput,
    )

    class Meta:
        model = Thread
        fields = ("title", "body", "note", "is_bounty")
        help_texts = {"title": "Mendukung LaTeX sebaris dengan $...$."}
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "field",
                    "placeholder": "Judul topik (mendukung $...$)",
                    "data-inline-latex-preview": "line",
                }
            ),
            "body": forms.Textarea(attrs=MARKDOWN_BODY | {"rows": 8}),
        }

    def __init__(self, *args, section_thread=False, **kwargs):
        super().__init__(*args, **kwargs)
        if section_thread or self.instance.is_note_discussion:
            self.fields.pop("note")
            self.fields.pop("is_bounty")
            return
        if self.instance.pk:
            self.fields.pop("is_bounty")
        if not self.is_bound and self.instance.note_id:
            self.initial["note"] = self.fields["note"].queryset.filter(
                pk=self.instance.note_id,
            ).first()

    @property
    def selected_note(self) -> StudyPost | None:
        if self.is_bound:
            return self.cleaned_data.get("note")
        return self.initial.get("note")


class ReplyForm(forms.ModelForm):
    class Meta:
        model = Reply
        fields = ("body",)
        labels = {"body": "Balasan"}
        widgets = {"body": forms.Textarea(attrs=MARKDOWN_BODY | {"rows": 6})}


class BountySubmissionForm(forms.Form):
    note = forms.ModelChoiceField(queryset=StudyPost.objects.none(), label="Catatan", widget=forms.Select(attrs={"class": "field"}))

    def __init__(self, *args, thread, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["note"].queryset = StudyPost.objects.filter(
            author=user, status=StudyPost.Status.PUBLISHED,
        ).exclude(bountysubmission__thread=thread)


class BountyReviewForm(forms.ModelForm):
    status = forms.ChoiceField(
        label="Keputusan", choices=[("", "Pilih keputusan"), *BountySubmission.Status.choices[1:]],
    )
    review_comment = forms.CharField(
        label="Komentar penilaian", max_length=2000,
        help_text="Mendukung LaTeX sebaris dengan $...$.",
        widget=forms.Textarea(attrs={"rows": 3, "data-inline-latex-preview": "multiline"}),
    )

    class Meta:
        model = BountySubmission
        fields = ("status", "review_comment")


class PdfPartThreadForm(forms.ModelForm):
    note_file = forms.ModelChoiceField(
        queryset=NoteFile.objects.none(),
        to_field_name="public_id",
        label="Berkas PDF",
        required=False,
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )
    pdf_page = forms.IntegerField(
        label="Halaman",
        min_value=1,
        max_value=10000,
        widget=forms.NumberInput(attrs={"class": "form-control form-control-sm", "min": "1", "step": "1", "placeholder": "1"}),
    )
    pdf_part = forms.CharField(
        label="Bagian / kutipan (opsional)",
        max_length=120,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "placeholder": "Contoh: Teorema 2.1, Gambar 3, atau Paragraf 2"}),
    )

    class Meta:
        model = Thread
        fields = ("note_file", "pdf_page", "pdf_part", "title", "body")
        labels = {
            "title": "Judul diskusi",
            "body": "Isi diskusi",
        }
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "form-control form-control-sm",
                    "placeholder": "Pertanyaan atau catatan untuk bagian ini (mendukung $...$)",
                    "data-inline-latex-preview": "line",
                }
            ),
            "body": forms.Textarea(
                attrs={
                    "class": "form-control form-control-sm",
                    "rows": 3,
                    "placeholder": "Tulis penjelasan, pertanyaan, atau rumus dengan Markdown dan $...$",
                    "data-inline-latex-preview": "multiline",
                }
            ),
        }

    def __init__(self, *args, note: StudyPost, **kwargs):
        super().__init__(*args, **kwargs)
        files = note.files.all()
        self.fields["note_file"].queryset = files
        if files.count() <= 1:
            self.fields["note_file"].widget = forms.HiddenInput()
            if not self.is_bound and files.exists():
                self.initial.setdefault("note_file", files.first())
