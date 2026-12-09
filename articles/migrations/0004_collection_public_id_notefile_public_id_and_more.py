import uuid

from django.db import migrations, models


MODEL_NAMES = ('collection', 'notefile', 'studypost')


def populate_public_ids(apps, schema_editor):
    database = schema_editor.connection.alias
    for name in MODEL_NAMES:
        rows = apps.get_model("articles", name).objects.using(database)
        pending = rows.filter(public_id__isnull=True).order_by("pk").only("public_id")
        while batch := list(pending[:500]):
            for row in batch:
                row.public_id = uuid.uuid4()
            rows.bulk_update(batch, ["public_id"])


class Migration(migrations.Migration):
    dependencies = [
        ('articles', '0003_article_image'),
    ]

    operations = [
        *[
            migrations.AddField(
                model_name=name,
                name="public_id",
                field=models.UUIDField(null=True, editable=False),
            )
            for name in MODEL_NAMES
        ],
        migrations.RunPython(populate_public_ids, migrations.RunPython.noop),
        *[
            migrations.AlterField(
                model_name=name,
                name="public_id",
                field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
            )
            for name in MODEL_NAMES
        ],
    ]
