import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [("organizations", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="ComponentCategory",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=120, unique=True)),
            ],
            options={"ordering": ["name"], "verbose_name_plural": "component categories"},
        ),
        migrations.CreateModel(
            name="Manufacturer",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=160, unique=True)),
                ("website_url", models.URLField(blank=True, max_length=500)),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="Unit",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("symbol", models.CharField(max_length=32, unique=True)),
                ("name", models.CharField(max_length=80)),
            ],
            options={"ordering": ["symbol"]},
        ),
        migrations.CreateModel(
            name="Component",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=200)),
                ("description", models.TextField(blank=True)),
                ("manufacturer_part_number", models.CharField(max_length=120)),
                ("technical_parameters", models.JSONField(blank=True, default=dict)),
                ("product_url", models.URLField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("category", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="components", to="component_catalog.componentcategory")),
                ("manufacturer", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="components", to="component_catalog.manufacturer")),
                ("unit", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="components", to="component_catalog.unit")),
            ],
            options={"ordering": ["manufacturer__name", "manufacturer_part_number"]},
        ),
        migrations.CreateModel(
            name="OrganizationComponent",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=200)),
                ("description", models.TextField(blank=True)),
                ("manufacturer_name", models.CharField(blank=True, max_length=160)),
                ("manufacturer_part_number", models.CharField(blank=True, max_length=120)),
                ("normalized_manufacturer", models.CharField(blank=True, editable=False, max_length=160)),
                ("normalized_mpn", models.CharField(blank=True, editable=False, max_length=120)),
                ("category_name", models.CharField(blank=True, max_length=120)),
                ("unit_symbol", models.CharField(blank=True, max_length=32)),
                ("technical_parameters", models.JSONField(blank=True, default=dict)),
                ("product_url", models.URLField(blank=True, max_length=500)),
                ("document_links", models.JSONField(blank=True, default=list)),
                ("private_notes", models.TextField(blank=True)),
                ("archived_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("organization", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="catalog_components", to="organizations.organization")),
                ("reference_component", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="organization_entries", to="component_catalog.component")),
            ],
            options={"ordering": ["name", "id"]},
        ),
        migrations.AddConstraint(
            model_name="component",
            constraint=models.UniqueConstraint(fields=("manufacturer", "manufacturer_part_number"), name="uniq_global_component_mpn"),
        ),
        migrations.AddIndex(
            model_name="organizationcomponent",
            index=models.Index(fields=["organization", "archived_at", "name"], name="component_org_active_name_idx"),
        ),
        migrations.AddConstraint(
            model_name="organizationcomponent",
            constraint=models.UniqueConstraint(condition=~models.Q(normalized_mpn=""), fields=("organization", "normalized_manufacturer", "normalized_mpn"), name="uniq_org_catalog_manufacturer_mpn"),
        ),
    ]
