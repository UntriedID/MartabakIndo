from django import forms

from .markdown import MAX_MARKDOWN_LENGTH
from .models import Collection, Rating, Report, StudyPost
from .validators import (
    MAX_SUMMARY_WORDS,
    MAX_TITLE_WORDS,
    count_words,
    validate_note_file,
)


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    widget = MultipleFileInput

    def clean(self, data, initial=None):
        if not data:
            return []
        files = data if isinstance(data, (list, tuple)) else [data]
        return [super(MultipleFileField, self).clean(item, initial) for item in files]


class StudyPostForm(forms.ModelForm):
    rights_confirmed = forms.BooleanField(
        required=True,
        label="Saya berhak membagikan catatan ini",
        error_messages={"required": "Centang pernyataan hak berbagi sebelum menyimpan."},
    )
    files = MultipleFileField(
        required=False,
        label="Berkas PDF",
        widget=MultipleFileInput(
            attrs={
                "class": "form-control",
                "accept": ".pdf,application/pdf",
                "data-file-input": "true",
            }
        ),
    )
    tags_text = forms.CharField(
        required=False,
        label="Tag",
        max_length=240,
        help_text="Pisahkan beberapa tag dengan koma.",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "contoh: kuis, UTS, UAS",
                "data-preset-tags": "true",
            }
        ),
    )

    class Meta:
        model = StudyPost
        fields = (
            "title",
            "post_type",
            "semester",
            "academic_year",
            "summary",
            "content",
        )
        labels = {
            "post_type": "Jenis catatan",
            "semester": "Semester",
            "academic_year": "Tahun ajaran",
            "summary": "Deskripsi singkat",
            "content": "Isi artikel",
        }
        help_texts = {
            "content": "Tulis isi artikel atau rangkuman catatan di sini.",
        }
        widgets = {
            "title": forms.TextInput(
                attrs={"class": "form-control title-input", "placeholder": "Contoh: Rangkuman struktur data", "data-autosave-field": "title"}
            ),
            "post_type": forms.Select(attrs={"class": "form-select", "data-post-type": "true"}),
            "semester": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Contoh: Semester 3 atau Semester 3-4",
                }
            ),
            "academic_year": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Contoh: 2026/2027"}
            ),
            "summary": forms.Textarea(
                attrs={"class": "form-control", "rows": 4, "placeholder": "Gambaran isi catatan dalam beberapa kalimat", "data-autosave-field": "summary"}
            ),
            "content": forms.Textarea(
                attrs={
                    "class": "form-control form-content",
                    "rows": 14,
                    "placeholder": "Mulai tulis di sini...",
                    "data-word-count": "true",
                    "data-autosave-field": "content",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["content"].strip = False
        if self.instance and self.instance.pk:
            self.fields["tags_text"].initial = ", ".join(
                self.instance.tags.values_list("name", flat=True)
            )

    def clean_title(self):
        title = self.cleaned_data["title"]
        if count_words(title) > MAX_TITLE_WORDS:
            raise forms.ValidationError(f"Judul maksimal {MAX_TITLE_WORDS} kata.")
        return title

    def clean_summary(self):
        summary = self.cleaned_data.get("summary", "")
        if count_words(summary) > MAX_SUMMARY_WORDS:
            raise forms.ValidationError(f"Deskripsi maksimal {MAX_SUMMARY_WORDS} kata.")
        return summary

    def clean_files(self):
        files = self.cleaned_data.get("files", [])
        post_type = self.data.get("post_type") or self.instance.post_type
        for upload in files:
            validate_note_file(upload, post_type)
        return files

    def clean(self):
        cleaned = super().clean()
        post_type = cleaned.get("post_type")
        content = cleaned.get("content") or ""
        files = cleaned.get("files", [])
        has_existing_files = bool(
            self.instance.pk and self.instance.files.exists()
        )

        if post_type == StudyPost.PostType.ARTICLE:
            if not content.strip():
                self.add_error("content", "Isi tulisan belum diisi.")
            if (
                self.instance.content_format == StudyPost.ContentFormat.MARKDOWN
                and len(content) > MAX_MARKDOWN_LENGTH
            ):
                self.add_error("content", f"Artikel maksimal {MAX_MARKDOWN_LENGTH:,} karakter.")
            if files:
                self.add_error("files", "Artikel ditulis di kolom isi tanpa berkas PDF.")
        elif post_type == StudyPost.PostType.PDF:
            if not files and not has_existing_files:
                self.add_error("files", "Pilih setidaknya satu file PDF.")

        return cleaned


class RatingForm(forms.ModelForm):
    class Meta:
        model = Rating
        fields = ("value",)
        labels = {"value": "Nilai"}
        widgets = {
            "value": forms.Select(
                choices=(
                    (5, "Sangat membantu (5 bintang)"),
                    (4, "Membantu (4 bintang)"),
                    (3, "Cukup membantu (3 bintang)"),
                    (2, "Kurang membantu (2 bintang)"),
                    (1, "Tidak membantu (1 bintang)"),
                ),
                attrs={"class": "form-select"},
            )
        }


class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ("reason", "details")
        labels = {"reason": "Alasan", "details": "Keterangan tambahan"}
        widgets = {
            "reason": forms.Select(attrs={"class": "form-select"}),
            "details": forms.Textarea(
                attrs={"class": "form-control", "rows": 3, "placeholder": "Jelaskan singkat (opsional)"}
            ),
        }


class CollectionForm(forms.ModelForm):
    class Meta:
        model = Collection
        fields = ("name",)
        labels = {"name": "Nama koleksi"}
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Contoh: Persiapan kuis, UTS & UAS"}
            )
        }
