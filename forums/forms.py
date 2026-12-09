from django import forms

from articles.models import StudyPost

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
        if section_thread or self.instance.heading_anchor:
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
