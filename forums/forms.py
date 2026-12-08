from django import forms

from articles.models import StudyPost

from .models import Comment, Reply, Thread


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ("body",)
        labels = {"body": "Komentar"}
        widgets = {
            "body": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Tulis komentar yang sopan",
                }
            )
        }


class ThreadForm(forms.ModelForm):
    class Meta:
        model = Thread
        fields = ("title", "body", "note")
        widgets = {"body": forms.Textarea(attrs={"rows": 6})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["note"].queryset = StudyPost.objects.filter(
            status=StudyPost.Status.PUBLISHED
        )


class ReplyForm(forms.ModelForm):
    class Meta:
        model = Reply
        fields = ("body",)
        labels = {"body": "Balasan"}
        widgets = {"body": forms.Textarea(attrs={"rows": 4})}
