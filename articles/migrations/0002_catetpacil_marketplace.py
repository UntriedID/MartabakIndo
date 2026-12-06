import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def convert_old_note_type(apps, schema_editor):
    StudyPost = apps.get_model("articles", "StudyPost")
    StudyPost.objects.filter(post_type="note").update(post_type="article")


class Migration(migrations.Migration):
    dependencies = [
        ("articles", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Semester",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("number", models.PositiveSmallIntegerField(unique=True, verbose_name="Semester")),
                ("name", models.CharField(blank=True, max_length=40, verbose_name="Nama")),
            ],
            options={"ordering": ("number",)},
        ),
        migrations.CreateModel(
            name="Course",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(blank=True, max_length=20, verbose_name="Kode mata kuliah")),
                ("name", models.CharField(max_length=120, verbose_name="Mata kuliah")),
                ("semester", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="courses", to="articles.semester")),
            ],
            options={
                "ordering": ("semester__number", "name"),
                "unique_together": {("semester", "name")},
            },
        ),
        migrations.CreateModel(
            name="Tag",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=40, unique=True, verbose_name="Tag")),
                ("slug", models.SlugField(unique=True)),
            ],
            options={"ordering": ("name",)},
        ),
        migrations.AddField(
            model_name="studypost",
            name="semester",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="notes", to="articles.semester", verbose_name="Semester"),
        ),
        migrations.AddField(
            model_name="studypost",
            name="course",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="notes", to="articles.course", verbose_name="Mata kuliah"),
        ),
        migrations.AddField(
            model_name="studypost",
            name="academic_year",
            field=models.CharField(blank=True, max_length=20, verbose_name="Tahun ajaran"),
        ),
        migrations.AddField(
            model_name="studypost",
            name="lecturer",
            field=models.CharField(blank=True, max_length=120, verbose_name="Dosen"),
        ),
        migrations.AddField(
            model_name="studypost",
            name="view_count",
            field=models.PositiveIntegerField(default=0, verbose_name="Dilihat"),
        ),
        migrations.AddField(
            model_name="studypost",
            name="download_count",
            field=models.PositiveIntegerField(default=0, verbose_name="Diunduh"),
        ),
        migrations.AddField(
            model_name="studypost",
            name="tags",
            field=models.ManyToManyField(blank=True, related_name="notes", to="articles.tag"),
        ),
        migrations.AlterField(
            model_name="studypost",
            name="content",
            field=models.TextField(blank=True, verbose_name="Isi tulisan"),
        ),
        migrations.RunPython(convert_old_note_type, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="studypost",
            name="post_type",
            field=models.CharField(
                choices=[
                    ("pdf", "PDF"),
                    ("handwritten", "Tulis tangan"),
                    ("article", "Artikel"),
                    ("table", "Tabel"),
                ],
                default="article",
                max_length=20,
                verbose_name="Jenis catatan",
            ),
        ),
        migrations.AlterField(
            model_name="studypost",
            name="status",
            field=models.CharField(
                choices=[("draft", "Draf"), ("published", "Publik"), ("hidden", "Disembunyikan")],
                default="draft",
                max_length=20,
                verbose_name="Status",
            ),
        ),
        migrations.AlterModelOptions(
            name="studypost",
            options={
                "ordering": ("-updated_at", "-created_at"),
                "verbose_name": "catatan",
                "verbose_name_plural": "catatan",
            },
        ),
        migrations.CreateModel(
            name="NoteFile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("file", models.FileField(upload_to="articles.models.note_file_upload_path", verbose_name="Berkas")),
                ("original_name", models.CharField(max_length=255)),
                ("position", models.PositiveSmallIntegerField(default=0)),
                ("uploaded_at", models.DateTimeField(auto_now_add=True)),
                ("note", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="files", to="articles.studypost")),
            ],
            options={"ordering": ("position", "id")},
        ),
        migrations.CreateModel(
            name="Comment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("body", models.TextField(max_length=2000, verbose_name="Komentar")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("author", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="note_comments", to=settings.AUTH_USER_MODEL)),
                ("note", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="comments", to="articles.studypost")),
                ("parent", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="replies", to="articles.comment")),
            ],
            options={"ordering": ("created_at",)},
        ),
        migrations.CreateModel(
            name="Rating",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("value", models.PositiveSmallIntegerField(validators=[django.core.validators.MinValueValidator(1), django.core.validators.MaxValueValidator(5)])),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("author", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="note_ratings", to=settings.AUTH_USER_MODEL)),
                ("note", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="ratings", to="articles.studypost")),
            ],
        ),
        migrations.AddConstraint(
            model_name="rating",
            constraint=models.UniqueConstraint(fields=("note", "author"), name="one_rating_per_note"),
        ),
        migrations.CreateModel(
            name="Bookmark",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("note", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="bookmarks", to="articles.studypost")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="note_bookmarks", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("-created_at",)},
        ),
        migrations.AddConstraint(
            model_name="bookmark",
            constraint=models.UniqueConstraint(fields=("note", "user"), name="one_bookmark_per_note"),
        ),
        migrations.CreateModel(
            name="Collection",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=80, verbose_name="Nama koleksi")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="note_collections", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("name",)},
        ),
        migrations.CreateModel(
            name="CollectionItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("added_at", models.DateTimeField(auto_now_add=True)),
                ("collection", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="items", to="articles.collection")),
                ("note", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="collection_items", to="articles.studypost")),
            ],
        ),
        migrations.AddField(
            model_name="collection",
            name="notes",
            field=models.ManyToManyField(
                related_name="collections",
                through="articles.CollectionItem",
                to="articles.studypost",
            ),
        ),
        migrations.AddConstraint(
            model_name="collection",
            constraint=models.UniqueConstraint(fields=("user", "name"), name="unique_user_collection"),
        ),
        migrations.AddConstraint(
            model_name="collectionitem",
            constraint=models.UniqueConstraint(fields=("collection", "note"), name="one_note_per_collection"),
        ),
        migrations.CreateModel(
            name="Report",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("reason", models.CharField(choices=[("copyright", "Pelanggaran hak cipta"), ("spam", "Spam"), ("inappropriate", "Konten tidak pantas"), ("wrong_course", "Mata kuliah salah"), ("other", "Lainnya")], max_length=24)),
                ("details", models.CharField(blank=True, max_length=500)),
                ("is_resolved", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("note", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="reports", to="articles.studypost")),
                ("reporter", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="note_reports", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("is_resolved", "-created_at")},
        ),
        migrations.CreateModel(
            name="Notification",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("message", models.CharField(max_length=240)),
                ("is_read", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("note", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, to="articles.studypost")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="notifications", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("-created_at",)},
        ),
    ]
