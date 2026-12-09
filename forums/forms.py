from django import forms

from articles.models import StudyPost

from .models import BountySubmission, Comment, Reply, Thread


MARKDOWN_BODY = {"class": "field", "data-editor-source": ""}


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
                    "placeholder": "Tulis komentar yang sopan",
                }
            )
        }


class ThreadForm(forms.ModelForm):
    class Meta:
        model = Thread
        fields = ("title", "body", "note", "is_bounty")
        widgets = {"body": forms.Textarea(attrs=MARKDOWN_BODY | {"rows": 8})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields.pop("is_bounty")
        self.fields["note"].queryset = StudyPost.objects.filter(
            status=StudyPost.Status.PUBLISHED
        )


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
        label="Komentar penilaian", max_length=2000, widget=forms.Textarea(attrs={"rows": 3}),
    )

    class Meta:
        model = BountySubmission
        fields = ("status", "review_comment")
