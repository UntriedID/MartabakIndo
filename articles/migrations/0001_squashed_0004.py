# Fresh installations create the final schema directly. The replaced files
# still provide the data backfills for partially migrated databases.

import uuid

import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

import articles.models


class Migration(migrations.Migration):
    replaces = [
        ('articles', '0001_initial'),
        ('articles', '0002_alter_studypost_summary_alter_studypost_title'),
        ('articles', '0003_article_image'),
        ('articles', '0004_collection_public_id_notefile_public_id_and_more'),
    ]

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Semester',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('number', models.PositiveSmallIntegerField(unique=True, verbose_name='Semester')),
                ('name', models.CharField(blank=True, max_length=40, verbose_name='Nama')),
            ],
            options={
                'ordering': ('number',),
            },
        ),
        migrations.CreateModel(
            name='Tag',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=40, unique=True, verbose_name='Tag')),
                ('slug', models.SlugField(unique=True)),
            ],
            options={
                'ordering': ('name',),
            },
        ),
        migrations.CreateModel(
            name='Collection',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('public_id', models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ('name', models.CharField(max_length=80, verbose_name='Nama koleksi')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='note_collections', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ('name',),
                'constraints': [models.UniqueConstraint(fields=('user', 'name'), name='unique_user_collection')],
            },
        ),
        migrations.CreateModel(
            name='Course',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(blank=True, max_length=20, verbose_name='Kode mata kuliah')),
                ('name', models.CharField(max_length=120, verbose_name='Mata kuliah')),
                ('semester', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='courses', to='articles.semester')),
            ],
            options={
                'ordering': ('semester__number', 'name'),
                'unique_together': {('semester', 'name')},
            },
        ),
        migrations.CreateModel(
            name='StudyPost',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('public_id', models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ('title', models.TextField(verbose_name='Judul')),
                ('post_type', models.CharField(choices=[('pdf', 'PDF'), ('article', 'Artikel')], default='article', max_length=20, verbose_name='Jenis catatan')),
                ('subject', models.CharField(blank=True, max_length=100, verbose_name='Mata pelajaran atau topik')),
                ('semester', models.CharField(blank=True, max_length=80, verbose_name='Semester')),
                ('academic_year', models.CharField(blank=True, max_length=20, verbose_name='Tahun ajaran')),
                ('lecturer', models.CharField(blank=True, max_length=120, verbose_name='Dosen')),
                ('summary', models.TextField(blank=True, verbose_name='Ringkasan')),
                ('content', models.TextField(blank=True, verbose_name='Isi tulisan')),
                ('content_format', models.CharField(choices=[('legacy', 'Format lama'), ('markdown', 'Markdown')], default='markdown', max_length=8)),
                ('status', models.CharField(choices=[('draft', 'Draf'), ('published', 'Publik'), ('hidden', 'Disembunyikan')], default='draft', max_length=20, verbose_name='Status')),
                ('view_count', models.PositiveIntegerField(default=0, verbose_name='Dilihat')),
                ('download_count', models.PositiveIntegerField(default=0, verbose_name='Diunduh')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Dibuat')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='Diperbarui')),
                ('author', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='study_posts', to=settings.AUTH_USER_MODEL)),
                ('course', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='notes', to='articles.course')),
                ('tags', models.ManyToManyField(blank=True, related_name='notes', to='articles.tag')),
            ],
            options={
                'verbose_name': 'catatan',
                'verbose_name_plural': 'catatan',
                'ordering': ('-updated_at', '-created_at'),
            },
        ),
        migrations.CreateModel(
            name='Report',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reason', models.CharField(choices=[('copyright', 'Pelanggaran hak cipta'), ('spam', 'Spam'), ('inappropriate', 'Konten tidak pantas'), ('wrong_course', 'Mata kuliah salah'), ('other', 'Lainnya')], max_length=24)),
                ('details', models.CharField(blank=True, max_length=500)),
                ('is_resolved', models.BooleanField(default=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('reporter', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='note_reports', to=settings.AUTH_USER_MODEL)),
                ('note', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='reports', to='articles.studypost')),
            ],
            options={
                'ordering': ('is_resolved', '-created_at'),
            },
        ),
        migrations.CreateModel(
            name='Notification',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('message', models.CharField(max_length=240)),
                ('is_read', models.BooleanField(default=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='notifications', to=settings.AUTH_USER_MODEL)),
                ('note', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, to='articles.studypost')),
            ],
            options={
                'ordering': ('-created_at',),
            },
        ),
        migrations.CreateModel(
            name='NoteFile',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('public_id', models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ('file', models.FileField(upload_to=articles.models.note_file_upload_path, verbose_name='Berkas')),
                ('original_name', models.CharField(max_length=255)),
                ('position', models.PositiveSmallIntegerField(default=0)),
                ('uploaded_at', models.DateTimeField(auto_now_add=True)),
                ('note', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='files', to='articles.studypost')),
            ],
            options={
                'ordering': ('position', 'id'),
            },
        ),
        migrations.CreateModel(
            name='CollectionItem',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('added_at', models.DateTimeField(auto_now_add=True)),
                ('collection', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='items', to='articles.collection')),
                ('note', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='collection_items', to='articles.studypost')),
            ],
            options={
                'constraints': [models.UniqueConstraint(fields=('collection', 'note'), name='one_note_per_collection')],
            },
        ),
        migrations.AddField(
            model_name='collection',
            name='notes',
            field=models.ManyToManyField(related_name='collections', through='articles.CollectionItem', to='articles.studypost'),
        ),
        migrations.CreateModel(
            name='Bookmark',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='note_bookmarks', to=settings.AUTH_USER_MODEL)),
                ('note', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='bookmarks', to='articles.studypost')),
            ],
            options={
                'ordering': ('-created_at',),
                'constraints': [models.UniqueConstraint(fields=('note', 'user'), name='one_bookmark_per_note')],
            },
        ),
        migrations.CreateModel(
            name='Rating',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('value', models.PositiveSmallIntegerField(validators=[django.core.validators.MinValueValidator(1), django.core.validators.MaxValueValidator(5)])),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('author', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='note_ratings', to=settings.AUTH_USER_MODEL)),
                ('note', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='ratings', to='articles.studypost')),
            ],
            options={
                'constraints': [models.UniqueConstraint(fields=('note', 'author'), name='one_rating_per_note')],
            },
        ),
        migrations.CreateModel(
            name='ArticleImage',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('file', models.FileField(upload_to='article-images/')),
                ('is_embedded', models.BooleanField(default=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('note', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='inline_images', to='articles.studypost')),
                ('uploader', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]
