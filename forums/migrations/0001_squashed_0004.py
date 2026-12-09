# Fresh installations create the final schema directly. The replaced files
# still provide the data backfills for partially migrated databases.

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    replaces = [
        ('forums', '0001_initial'),
        ('forums', '0002_reply_body_format_thread_body_format'),
        ('forums', '0003_comment_heading_anchor_comment_heading_title_and_more'),
        ('forums', '0004_bountysubmission_public_id_comment_public_id_and_more'),
    ]

    initial = True

    dependencies = [
        # Django resolves this to the articles squash when it can use that replacement.
        ('articles', '0003_article_image'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Thread',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('body', models.TextField(max_length=10000, verbose_name='Isi')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('title', models.CharField(max_length=200, verbose_name='Judul')),
                ('author', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                ('note', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='articles.studypost', verbose_name='Catatan terkait')),
                ('body_format', models.CharField(choices=[('plain', 'Teks biasa'), ('markdown', 'Markdown')], default='markdown', max_length=8)),
                ('is_bounty', models.BooleanField(default=False, verbose_name='Buka bounty untuk catatan')),
                ('public_id', models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
            ],
            options={
                'ordering': ('-created_at', '-pk'),
            },
        ),
        migrations.CreateModel(
            name='Reply',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('body', models.TextField(max_length=10000, verbose_name='Isi')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('author', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
                ('thread', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='replies', to='forums.thread')),
                ('body_format', models.CharField(choices=[('plain', 'Teks biasa'), ('markdown', 'Markdown')], default='markdown', max_length=8)),
                ('heading_anchor', models.TextField(blank=True)),
                ('heading_title', models.TextField(blank=True)),
                ('public_id', models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
            ],
            options={
                'ordering': ('created_at', 'pk'),
            },
        ),
        migrations.CreateModel(
            name='ForumImage',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('file', models.FileField(upload_to='forum-images/')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('reply', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='inline_images', to='forums.reply')),
                ('thread', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='inline_images', to='forums.thread')),
                ('uploader', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'constraints': [models.CheckConstraint(condition=models.Q(('thread__isnull', True), ('reply__isnull', True), _connector='OR'), name='forum_image_has_at_most_one_entry')],
            },
        ),
        migrations.CreateModel(
            name='BountySubmission',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('status', models.CharField(choices=[('pending', 'Menunggu tanggapan'), ('accepted', 'Diterima'), ('declined', 'Ditolak')], default='pending', max_length=8)),
                ('review_comment', models.TextField(blank=True, max_length=2000, verbose_name='Komentar penilaian')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('note', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='articles.studypost')),
                ('thread', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='submissions', to='forums.thread')),
                ('public_id', models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
            ],
            options={
                'ordering': ('created_at', 'pk'),
                'constraints': [models.UniqueConstraint(fields=('thread', 'note'), name='unique_bounty_submission')],
            },
        ),
        migrations.CreateModel(
            name='Comment',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('body', models.TextField(max_length=2000, verbose_name='Komentar')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('author', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='note_comments', to=settings.AUTH_USER_MODEL)),
                ('note', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='comments', to='articles.studypost')),
                ('parent', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='replies', to='forums.comment')),
                ('heading_anchor', models.TextField(blank=True)),
                ('heading_title', models.TextField(blank=True)),
                ('public_id', models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
            ],
            options={
                'verbose_name': 'komentar',
                'verbose_name_plural': 'komentar',
                'ordering': ('created_at',),
            },
        ),
    ]
