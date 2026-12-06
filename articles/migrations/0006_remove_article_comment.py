from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("articles", "0005_flexible_semester_remove_major"),
        ("forums", "0002_copy_article_comments"),
    ]

    operations = [migrations.DeleteModel(name="Comment")]
