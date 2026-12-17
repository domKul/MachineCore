from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("catalog_costs", "0005_stock_movements")]

    operations = [
        migrations.AddField(
            model_name="foldercomponent",
            name="from_stock",
            field=models.BooleanField(default=False),
        ),
    ]
