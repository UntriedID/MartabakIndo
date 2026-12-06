from django.db import migrations, models


def move_legacy_types_to_article(apps, schema_editor):
    StudyPost = apps.get_model("articles", "StudyPost")
    StudyPost.objects.filter(post_type__in=("handwritten", "table")).update(
        post_type="article"
    )


class Migration(migrations.Migration):
    dependencies = [
        ("articles", "0002_catetpacil_marketplace"),
    ]

    operations = [
        migrations.RunPython(move_legacy_types_to_article, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="studypost",
            name="post_type",
            field=models.CharField(
                choices=[("pdf", "PDF"), ("article", "Artikel")],
                default="article",
                max_length=20,
                verbose_name="Jenis catatan",
            ),
        ),
    ]
