from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog_costs", "0001_initial"),
        ("users", "0004_account_administration"),
    ]

    operations = [
        migrations.AlterField(
            model_name="pricehistory",
            name="actor",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                related_name="price_history_created",
            ),
        ),
        migrations.AlterField(
            model_name="component",
            name="created_by",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                related_name="components_created",
            ),
        ),
        migrations.AlterField(
            model_name="foldercomponent",
            name="created_by",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                related_name="folder_components_created",
            ),
        ),
    ]
