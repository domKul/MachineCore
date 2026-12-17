from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("catalog_costs", "0002_nullable_account_attribution")]

    operations = [
        migrations.AddField(
            model_name="component",
            name="warehouse_number",
            field=models.CharField(max_length=10, null=True, editable=False),
        ),
        migrations.AddField(
            model_name="component",
            name="stock_quantity",
            field=models.PositiveIntegerField(default=0),
        ),
    ]
