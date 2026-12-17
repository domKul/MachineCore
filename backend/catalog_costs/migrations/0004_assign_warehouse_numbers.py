import secrets

from django.db import migrations


def assign_warehouse_numbers(apps, schema_editor):
    component = apps.get_model("catalog_costs", "Component")
    database = schema_editor.connection.alias
    used = set()
    batch = []
    for item in component.objects.using(database).only("id", "warehouse_number").iterator():
        number = str(1_000_000_000 + secrets.randbelow(9_000_000_000))
        while number in used:
            number = str(1_000_000_000 + secrets.randbelow(9_000_000_000))
        used.add(number)
        item.warehouse_number = number
        batch.append(item)
        if len(batch) == 1000:
            component.objects.using(database).bulk_update(batch, ["warehouse_number"])
            batch = []
    if batch:
        component.objects.using(database).bulk_update(batch, ["warehouse_number"])


class Migration(migrations.Migration):
    dependencies = [("catalog_costs", "0003_warehouse_stock")]
    operations = [migrations.RunPython(assign_warehouse_numbers, migrations.RunPython.noop)]
