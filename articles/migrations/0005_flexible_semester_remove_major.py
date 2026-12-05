from django.db import migrations, models


def copy_semester_labels(apps, schema_editor):
    StudyPost = apps.get_model("articles", "StudyPost")
    database = schema_editor.connection.alias

    posts = StudyPost.objects.using(database).select_related(
        "semester", "course__semester"
    )
    for post in posts.iterator():
        semester = post.semester
        if semester is None and post.course_id:
            semester = post.course.semester
        if semester is not None:
            StudyPost.objects.using(database).filter(pk=post.pk).update(
                semester_label=semester.name or f"Semester {semester.number}"
            )


class Migration(migrations.Migration):
    dependencies = [("articles", "0004_studypost_major")]

    operations = [
        migrations.AddField(
            model_name="studypost",
            name="semester_label",
            field=models.CharField(blank=True, default="", max_length=80, verbose_name="Semester"),
        ),
        migrations.RunPython(copy_semester_labels, migrations.RunPython.noop),
        migrations.RemoveField(model_name="studypost", name="semester"),
        migrations.RenameField(
            model_name="studypost", old_name="semester_label", new_name="semester"
        ),
        migrations.AlterField(
            model_name="studypost",
            name="semester",
            field=models.CharField(blank=True, max_length=80, verbose_name="Semester"),
        ),
        migrations.RemoveField(model_name="studypost", name="major"),
    ]
