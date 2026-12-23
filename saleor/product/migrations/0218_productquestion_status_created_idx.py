import django.db.models
from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("product", "0217_productquestion"),
    ]

    operations = [
        AddIndexConcurrently(
            model_name="productquestion",
            index=django.db.models.Index(
                fields=["status", "created_at"],
                name="productq_stat_created_idx",
            ),
        ),
    ]
