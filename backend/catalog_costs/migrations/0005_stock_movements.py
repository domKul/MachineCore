import uuid

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

import catalog_costs.models


class Migration(migrations.Migration):
    dependencies = [("catalog_costs", "0004_assign_warehouse_numbers")]
    operations = [
        migrations.AlterField(
            model_name="component",
            name="warehouse_number",
            field=models.CharField(
                max_length=10,
                unique=True,
                editable=False,
                default=catalog_costs.models.generate_warehouse_number,
            ),
        ),
        migrations.CreateModel(
            name="StockMovement",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("request_id", models.UUIDField()),
                ("delta", models.IntegerField()),
                ("previous_quantity", models.PositiveIntegerField()),
                ("new_quantity", models.PositiveIntegerField()),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now, editable=False)),
                ("actor", models.ForeignKey(
                    null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL,
                )),
                ("component", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="stock_movements", to="catalog_costs.component",
                )),
                ("organization", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT, to="organizations.organization",
                )),
            ],
            options={
                "ordering": ["-created_at"],
                "constraints": [models.UniqueConstraint(
                    fields=("component", "request_id"), name="unique_stock_request",
                )],
            },
        ),
    ]
