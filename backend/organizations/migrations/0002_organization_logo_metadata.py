from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("organizations", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="organization",
            name="logo_storage_key",
            field=models.CharField(blank=True, max_length=32),
        ),
        migrations.AddField(
            model_name="organization",
            name="logo_content_type",
            field=models.CharField(blank=True, max_length=80),
        ),
    ]
