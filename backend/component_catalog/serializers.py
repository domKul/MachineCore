from rest_framework import serializers

from component_catalog.models import Component, ComponentCategory, Manufacturer, OrganizationComponent, Unit


class ManufacturerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Manufacturer
        fields = ["id", "name", "website_url"]


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ComponentCategory
        fields = ["id", "name"]


class UnitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unit
        fields = ["id", "symbol", "name"]


class ComponentSerializer(serializers.ModelSerializer):
    manufacturer = ManufacturerSerializer(read_only=True)
    category = CategorySerializer(read_only=True)
    unit = UnitSerializer(read_only=True)

    class Meta:
        model = Component
        fields = ["id", "name", "description", "manufacturer", "manufacturer_part_number", "category", "unit", "technical_parameters", "product_url"]


class OrganizationComponentSerializer(serializers.ModelSerializer):
    reference_component = serializers.PrimaryKeyRelatedField(queryset=Component.objects.all(), required=False, allow_null=True)

    class Meta:
        model = OrganizationComponent
        fields = ["id", "reference_component", "name", "description", "manufacturer_name", "manufacturer_part_number", "category_name", "unit_symbol", "technical_parameters", "product_url", "document_links", "private_notes", "archived_at", "created_at", "updated_at"]
        read_only_fields = ["id", "archived_at", "created_at", "updated_at"]

    def validate(self, attrs):
        for field in ("name", "manufacturer_name", "manufacturer_part_number", "category_name", "unit_symbol", "private_notes"):
            if field in attrs and isinstance(attrs[field], str):
                attrs[field] = attrs[field].strip()
        if "name" in attrs and not attrs["name"]:
            raise serializers.ValidationError({"name": "Nazwa komponentu jest wymagana."})
        params = attrs.get("technical_parameters", {})
        if not isinstance(params, dict):
            raise serializers.ValidationError({"technical_parameters": "Parametry muszą być obiektem JSON."})
        links = attrs.get("document_links", [])
        if not isinstance(links, list) or len(links) > 20:
            raise serializers.ValidationError({"document_links": "Podaj maksymalnie 20 linków do dokumentacji."})
        validated_links = []
        for link in links:
            if not isinstance(link, dict) or set(link) - {"title", "url"} or not isinstance(link.get("title"), str) or not isinstance(link.get("url"), str) or not link["url"].startswith("https://"):
                raise serializers.ValidationError({"document_links": "Każdy wpis wymaga nazwy i bezpiecznego adresu HTTPS."})
            validated_links.append({"title": link["title"].strip()[:120], "url": link["url"][:500]})
        attrs["document_links"] = validated_links
        return attrs
