from django.db import migrations


def copy_comments(apps, schema_editor):
    OldComment = apps.get_model("articles", "Comment")
    Comment = apps.get_model("forums", "Comment")
    database = schema_editor.connection.alias
    copies = [
        Comment(
            id=row.id,
            body=row.body,
            created_at=row.created_at,
            author_id=row.author_id,
            note_id=row.note_id,
            parent_id=row.parent_id,
        )
        for row in OldComment.objects.using(database).order_by("pk").iterator()
    ]
    Comment.objects.using(database).bulk_create(copies, ignore_conflicts=True)


class Migration(migrations.Migration):
    dependencies = [
        ("articles", "0005_flexible_semester_remove_major"),
        ("forums", "0001_initial"),
    ]

    operations = [migrations.RunPython(copy_comments, migrations.RunPython.noop)]
