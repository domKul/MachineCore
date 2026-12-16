from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("organizations", "0003_company_purge_record"),
        ("users", "0004_account_administration"),
    ]

    operations = [
        migrations.AlterField(
            model_name="organizationmembership",
            name="invited_by",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                blank=True,
                related_name="issued_memberships",
            ),
        ),
        migrations.AlterField(
            model_name="organizationinvitation",
            name="created_by",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                related_name="organization_invitations_created",
            ),
        ),
        migrations.AlterField(
            model_name="organizationinvitation",
            name="claimed_by",
            field=models.ForeignKey(
                settings.AUTH_USER_MODEL,
                on_delete=models.SET_NULL,
                null=True,
                blank=True,
                related_name="organization_invitations_claimed",
            ),
        ),
    ]
