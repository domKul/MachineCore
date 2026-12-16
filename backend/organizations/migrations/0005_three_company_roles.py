from django.db import migrations, models


def consolidate_roles(apps, schema_editor):
    alias = schema_editor.connection.alias
    for model_name in ("OrganizationMembership", "OrganizationInvitation"):
        model = apps.get_model("organizations", model_name)
        model.objects.using(alias).filter(role="admin").update(role="owner")
        model.objects.using(alias).filter(role="project_manager").update(role="editor")


class Migration(migrations.Migration):
    dependencies = [("organizations", "0004_nullable_account_attribution")]

    operations = [
        migrations.RunPython(consolidate_roles, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="organizationmembership",
            name="role",
            field=models.CharField(
                max_length=24,
                choices=[
                    ("owner", "Administrator firmy"),
                    ("editor", "Edytor projektu"),
                    ("observer", "Obserwator"),
                ],
            ),
        ),
        migrations.AlterField(
            model_name="organizationinvitation",
            name="role",
            field=models.CharField(
                max_length=24,
                choices=[
                    ("owner", "Administrator firmy"),
                    ("editor", "Edytor projektu"),
                    ("observer", "Obserwator"),
                ],
            ),
        ),
    ]
