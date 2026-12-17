from decimal import Decimal, localcontext

from rest_framework import serializers

from catalog_costs.models import Component, FolderComponent, PriceHistory


class ComponentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Component
        fields = [
            "id",
            "warehouse_number",
            "stock_quantity",
            "name",
            "manufacturer",
            "part_number",
            "description",
            "default_unit_price",
            "currency",
            "tax_basis",
            "supplier",
            "product_url",
            "photo_url",
            "documentation_url",
            "is_archived",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id", "warehouse_number", "stock_quantity", "is_archived", "created_at", "updated_at"
        ]


class ComponentFieldsSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=240, trim_whitespace=True)
    manufacturer = serializers.CharField(max_length=200, required=False, allow_blank=True)
    part_number = serializers.CharField(max_length=160, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True, max_length=10000)
    default_unit_price = serializers.DecimalField(
        max_digits=18, decimal_places=4, min_value=Decimal(0), required=False, allow_null=True
    )
    currency = serializers.CharField(max_length=3, required=False)
    tax_basis = serializers.ChoiceField(choices=Component.TaxBasis.choices, required=False)
    supplier = serializers.CharField(max_length=240, required=False, allow_blank=True)
    product_url = serializers.URLField(max_length=2048, required=False, allow_blank=True)
    photo_url = serializers.URLField(max_length=2048, required=False, allow_blank=True)
    documentation_url = serializers.URLField(max_length=2048, required=False, allow_blank=True)


class ComponentCreateSerializer(ComponentFieldsSerializer):
    initial_stock_quantity = serializers.IntegerField(
        min_value=0, max_value=2_147_483_647, default=0
    )


class ComponentUpdateSerializer(ComponentFieldsSerializer):
    name = serializers.CharField(max_length=240, trim_whitespace=True, required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Podaj zmieniane dane komponentu.")
        return attrs


class ArchiveSerializer(serializers.Serializer):
    archived = serializers.BooleanField()


class StockAdjustmentSerializer(serializers.Serializer):
    delta = serializers.IntegerField(min_value=-2_147_483_647, max_value=2_147_483_647)
    request_id = serializers.UUIDField()


class FolderComponentCreateSerializer(serializers.Serializer):
    component_id = serializers.UUIDField()
    from_stock = serializers.BooleanField(default=False)
    quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, min_value=Decimal("0.0001")
    )
    unit = serializers.CharField(max_length=32, trim_whitespace=True)
    unit_price = serializers.DecimalField(
        max_digits=18, decimal_places=4, min_value=Decimal(0), required=False, allow_null=True
    )
    currency = serializers.CharField(max_length=3, required=False)
    tax_basis = serializers.ChoiceField(choices=FolderComponent.TaxBasis.choices, required=False)
    item_url = serializers.URLField(max_length=2048, required=False, allow_blank=True)


class FolderComponentUpdateSerializer(serializers.Serializer):
    quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, min_value=Decimal("0.0001"), required=False
    )
    unit = serializers.CharField(max_length=32, trim_whitespace=True, required=False)
    unit_price = serializers.DecimalField(
        max_digits=18, decimal_places=4, min_value=Decimal(0), required=False, allow_null=True
    )
    currency = serializers.CharField(max_length=3, required=False)
    tax_basis = serializers.ChoiceField(choices=FolderComponent.TaxBasis.choices, required=False)
    item_url = serializers.URLField(max_length=2048, required=False, allow_blank=True)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Podaj zmieniane dane pozycji.")
        return attrs


class FolderComponentSerializer(serializers.ModelSerializer):
    component_name = serializers.CharField(source="component.name", read_only=True)
    manufacturer = serializers.CharField(source="component.manufacturer", read_only=True)
    part_number = serializers.CharField(source="component.part_number", read_only=True)
    amount = serializers.SerializerMethodField()

    class Meta:
        model = FolderComponent
        fields = [
            "id",
            "folder_id",
            "component_id",
            "from_stock",
            "component_name",
            "manufacturer",
            "part_number",
            "quantity",
            "unit",
            "unit_price",
            "currency",
            "tax_basis",
            "item_url",
            "amount",
            "is_archived",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "folder_id",
            "component_id",
            "component_name",
            "manufacturer",
            "part_number",
            "amount",
            "is_archived",
            "created_at",
            "updated_at",
        ]

    def get_amount(self, row):
        if row.unit_price is None:
            return None
        with localcontext() as decimal_context:
            decimal_context.prec = 50
            return str(row.quantity * row.unit_price)


class PriceHistorySerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = PriceHistory
        fields = [
            "id",
            "component_id",
            "folder_component_id",
            "old_amount",
            "new_amount",
            "old_currency",
            "new_currency",
            "old_tax_basis",
            "new_tax_basis",
            "source",
            "source_url",
            "actor_name",
            "created_at",
        ]
        read_only_fields = fields

    def get_actor_name(self, history):
        return (
            (history.actor.get_full_name() or history.actor.email)
            if history.actor
            else "Usunięte konto"
        )
