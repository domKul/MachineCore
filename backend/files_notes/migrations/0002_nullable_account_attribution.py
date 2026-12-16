from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("files_notes", "0001_initial"),
        ("users", "0004_account_administration"),
    ]

    operations = [
        migrations.AlterField(
            model_name="fileasset",
            name="uploaded_by",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                related_name="uploaded_files",
            ),
        ),
        migrations.AlterField(
            model_name="fileattachment",
            name="created_by",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                related_name="file_attachments_created",
            ),
        ),
        migrations.AlterField(
            model_name="note",
            name="created_by",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                related_name="notes_created",
            ),
        ),
        migrations.AlterField(
            model_name="link",
            name="created_by",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                related_name="links_created",
            ),
        ),
    ]
