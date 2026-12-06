import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="StudyPost",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("title", models.CharField(max_length=200, verbose_name="Judul")),
                (
                    "post_type",
                    models.CharField(
                        choices=[
                            ("article", "Artikel"),
                            ("note", "Catatan belajar"),
                        ],
                        default="note",
                        max_length=20,
                        verbose_name="Jenis tulisan",
                    ),
                ),
                (
                    "subject",
                    models.CharField(
                        blank=True,
                        max_length=100,
                        verbose_name="Mata pelajaran atau topik",
                    ),
                ),
                (
                    "summary",
                    models.CharField(
                        blank=True, max_length=280, verbose_name="Ringkasan"
                    ),
                ),
                ("content", models.TextField(verbose_name="Isi tulisan")),
                (
                    "status",
                    models.CharField(
                        choices=[("draft", "Draf"), ("published", "Terbit")],
                        default="draft",
                        max_length=20,
                        verbose_name="Status",
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Dibuat")),
                (
                    "updated_at",
                    models.DateTimeField(auto_now=True, verbose_name="Diperbarui"),
                ),
                (
                    "author",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="study_posts",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "artikel atau catatan",
                "verbose_name_plural": "artikel dan catatan",
                "ordering": ("-updated_at", "-created_at"),
            },
        ),
    ]
