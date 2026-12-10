import re
from uuid import UUID

from django import forms
from django.utils.html import format_html

from .markdown import MAX_MARKDOWN_LENGTH
from .models import Collection, Course, Rating, Report, StudyPost, Tag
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


class SemesterNumberField(forms.IntegerField):
    default_error_messages = {"invalid": "Masukkan angka bulat untuk semester."}
    max_length = StudyPost._meta.get_field("semester").max_length

    def to_python(self, value) -> int | None:
        if value in self.empty_values:
            return None
        value = str(value).strip()
        if not value:
            return None
        if len(value) > self.max_length or not re.fullmatch(r"[+-]?[0-9]+", value):
            raise forms.ValidationError(self.error_messages["invalid"], code="invalid")
        return super().to_python(value)


class SemesterFilterForm(forms.Form):
    semester = SemesterNumberField(
        required=False,
        label="Semester",
        widget=forms.NumberInput(
            attrs={"class": "form-control", "id": "filter-semester", "placeholder": "3", "step": "1"},
        ),
    )


class StudyPostSemesterForm(forms.ModelForm):
    semester = SemesterNumberField(
        required=False,
        label="Semester",
        widget=forms.NumberInput(attrs={"class": "field", "placeholder": "3", "step": "1"}),
    )

    class Meta:
        model = StudyPost
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.legacy_semester = ""
        saved_semester = self.initial.get("semester")
        field = self.fields["semester"]
        try:
            self.initial["semester"] = field.to_python(saved_semester)
        except forms.ValidationError:
            self.legacy_semester = saved_semester
            self.initial["semester"] = None
            field.help_text = format_html(
                "Semester lama adalah {}. Masukkan angka bulat untuk menggantinya.", saved_semester,
            )

    def clean_semester(self) -> str:
        number = self.cleaned_data["semester"]
        return self.legacy_semester if number is None else str(number)


class StudyPostForm(StudyPostSemesterForm):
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
                "class": "field",
                "accept": ".pdf,application/pdf",
                "data-file-input": "true",
            }
        ),
    )
    tags_text = forms.CharField(
        required=False,
        label="Tag",
        max_length=240,
        help_text="Pisahkan tag dengan koma.",
        widget=forms.TextInput(
            attrs={
                "class": "field",
                "placeholder": "Kuis, UTS, UAS",
                "data-tag-value": "",
            }
        ),
    )

    class Meta:
        model = StudyPost
        fields = (
            "title",
            "post_type",
            "course",
            "subject",
            "semester",
            "academic_year",
            "lecturer",
            "summary",
            "content",
        )
        labels = {
            "post_type": "Jenis catatan",
            "course": "Mata kuliah",
            "subject": "Topik / mata kuliah lain",
            "academic_year": "Tahun ajaran",
            "lecturer": "Dosen pengampu",
            "summary": "Deskripsi singkat",
            "content": "Isi artikel",
        }
        help_texts = {
            "title": "Mendukung LaTeX sebaris dengan $...$.",
            "course": "Pilih dari daftar mata kuliah jika tersedia.",
            "subject": "Opsional — isi jika mata kuliah belum ada di daftar.",
            "summary": "Mendukung LaTeX sebaris dengan $...$.",
            "content": "Tulis isi artikel atau rangkuman catatan di sini.",
        }
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "field title-input",
                    "placeholder": "Contoh: Rangkuman struktur data atau Teorema $a^2 + b^2 = c^2$",
                    "data-autosave-field": "title",
                    "data-inline-latex-preview": "line",
                }
            ),
            "post_type": forms.Select(attrs={"class": "field", "data-post-type": "true"}),
            "course": forms.Select(attrs={"class": "field"}),
            "subject": forms.TextInput(
                attrs={"class": "field", "placeholder": "Contoh: Aljabar Linear"}
            ),
            "academic_year": forms.TextInput(
                attrs={"class": "field", "placeholder": "Contoh: 2026/2027"}
            ),
            "lecturer": forms.TextInput(
                attrs={"class": "field", "placeholder": "Contoh: Dr. Budi Santoso"}
            ),
            "summary": forms.Textarea(
                attrs={
                    "class": "field",
                    "rows": 4,
                    "placeholder": "Gambaran isi catatan dalam beberapa kalimat (mendukung $...$)",
                    "data-autosave-field": "summary",
                    "data-inline-latex-preview": "multiline",
                }
            ),
            "content": forms.Textarea(
                attrs={
                    "class": "field form-content",
                    "rows": 14,
                    "placeholder": "Mulai tulis di sini...",
                    "data-autosave-field": "content",
                    "data-editor-source": "",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["content"].strip = False
        self.fields["course"].queryset = Course.objects.select_related("semester").all()
        self.fields["course"].empty_label = "Pilih mata kuliah (opsional)"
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

    def clean_tags_text(self) -> str:
        value = self.cleaned_data["tags_text"]
        max_length = Tag._meta.get_field("name").max_length
        if any(len(tag.strip()) > max_length for tag in value.split(",")):
            raise forms.ValidationError(f"Setiap tag maksimal {max_length} karakter.")
        return value

    def clean_files(self):
        files = self.cleaned_data.get("files", [])
        post_type = self.data.get("post_type") or self.instance.post_type
        for upload in files:
            validate_note_file(upload, post_type)
        return files

    def clean(self):
        cleaned = super().clean()
        course = cleaned.get("course")
        if course is not None and course.semester_id and not cleaned.get("semester"):
            cleaned["semester"] = str(course.semester.number)
        post_type = cleaned.get("post_type")
        content = cleaned.get("content") or ""
        files = cleaned.get("files", [])
        remove_file_ids: set[UUID] = set()
        existing_file_order: list[UUID] = []
        has_existing_files = False
        if self.instance.pk:
            remove_file_ids = set(self._parse_uuid_values("remove_files"))
            existing_file_order = self._parse_uuid_values("existing_file_order")
            has_existing_files = self.instance.files.exclude(
                public_id__in=remove_file_ids
            ).exists()
        cleaned["remove_file_ids"] = remove_file_ids
        cleaned["existing_file_order"] = existing_file_order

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

    def _parse_uuid_values(self, key: str) -> list[UUID]:
        if hasattr(self.data, "getlist"):
            raw_values = self.data.getlist(key)
        else:
            raw = self.data.get(key)
            raw_values = raw if isinstance(raw, (list, tuple)) else ([raw] if raw else [])
        parsed: list[UUID] = []
        for value in raw_values:
            try:
                parsed.append(UUID(str(value)))
            except ValueError:
                continue
        return parsed


class EditSuggestionForm(forms.Form):
    revision = forms.CharField(widget=forms.HiddenInput)
    replacement = forms.CharField(
        required=False, strip=False, max_length=MAX_MARKDOWN_LENGTH, label="Usulan Markdown",
        widget=forms.Textarea(attrs={"class": "field font-mono", "rows": 12, "data-editor-source": ""}),
    )
    reason = forms.CharField(
        max_length=2000, label="Alasan perubahan",
        help_text="Mendukung LaTeX sebaris dengan $...$.",
        widget=forms.Textarea(attrs={"class": "field", "rows": 3, "data-inline-latex-preview": "multiline"}),
    )


class SuggestionDecisionForm(forms.Form):
    action = forms.ChoiceField(choices=[("accept", "Terima"), ("reject", "Tolak"), ("withdraw", "Tarik")])
    review_note = forms.CharField(
        required=False, max_length=2000, label="Catatan peninjau",
        help_text="Mendukung LaTeX sebaris dengan $...$.",
        widget=forms.Textarea(attrs={"class": "field", "rows": 3, "data-inline-latex-preview": "multiline"}),
    )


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
                attrs={"class": "field"},
            )
        }


class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ("reason", "details")
        labels = {"reason": "Alasan", "details": "Keterangan tambahan"}
        widgets = {
            "reason": forms.Select(attrs={"class": "field"}),
            "details": forms.Textarea(
                attrs={"class": "field", "rows": 3, "placeholder": "Jelaskan singkat (opsional)"}
            ),
        }


class CollectionForm(forms.ModelForm):
    class Meta:
        model = Collection
        fields = ("name",)
        labels = {"name": "Nama koleksi"}
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "field", "placeholder": "Contoh: Persiapan kuis, UTS & UAS"}
            )
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if (
            self.user is not None
            and Collection.objects.filter(user=self.user, name=name)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError("Kamu sudah punya folder dengan nama ini.")
        return name
