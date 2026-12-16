from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("projects", "0005_project_purge_record"),
        ("users", "0004_account_administration"),
    ]

    operations = [
        migrations.AlterField(
            model_name="project",
            name="created_by",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                related_name="projects_created",
            ),
        ),
        migrations.AlterField(
            model_name="folder",
            name="created_by",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                related_name="folders_created",
            ),
        ),
        migrations.AlterField(
            model_name="task",
            name="created_by",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                related_name="tasks_created",
            ),
        ),
        migrations.AlterField(
            model_name="mapnodeposition",
            name="updated_by",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                related_name="map_positions_updated",
            ),
        ),
    ]
