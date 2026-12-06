from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("articles", "0003_keep_only_article_and_pdf"),
    ]

    operations = [
        migrations.AddField(
            model_name="studypost",
            name="major",
            field=models.CharField(
                blank=True,
                choices=[
                    ("ilmu-komputer", "Ilmu Komputer"),
                    ("ilmu-komputer-kki", "Ilmu Komputer KKI"),
                    ("sistem-informasi", "Sistem Informasi"),
                    ("kecerdasan-artificial", "Kecerdasan Artificial"),
                ],
                default="",
                max_length=32,
                verbose_name="Jurusan",
            ),
        ),
    ]
