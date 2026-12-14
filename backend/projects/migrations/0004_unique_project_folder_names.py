from django.db import migrations, models
from django.db.models.functions import Lower, Trim


def make_existing_names_unique(apps, schema_editor):
    Folder = apps.get_model("projects", "Folder")
    database = schema_editor.connection.alias
    used_names = {}
    folders = Folder.objects.using(database).order_by("project_id", "created_at", "id")
    for folder in folders.only("id", "project_id", "name").iterator():
        project_names = used_names.setdefault(folder.project_id, set())
        base_name = folder.name.strip() or "Teczka"
        normalized_name = base_name.lower()
        if normalized_name not in project_names:
            project_names.add(normalized_name)
            continue

        suffix_number = 2
        while True:
            suffix = f" ({suffix_number})"
            candidate = f"{base_name[: 200 - len(suffix)]}{suffix}"
            normalized_candidate = candidate.lower()
            if normalized_candidate not in project_names:
                break
            suffix_number += 1
        folder.name = candidate
        folder.save(using=database, update_fields=["name"])
        project_names.add(normalized_candidate)


class Migration(migrations.Migration):
    dependencies = [
        ("projects", "0003_folder_color"),
    ]

    operations = [
        migrations.RunPython(make_existing_names_unique, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="folder",
            constraint=models.UniqueConstraint(
                Lower(Trim("name")), "project", name="uniq_project_folder_name_ci"
            ),
        ),
    ]
