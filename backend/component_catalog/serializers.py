from urllib.parse import urlsplit

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from rest_framework import serializers

from component_catalog.models import (
    Component,
    ComponentCategory,
    Manufacturer,
    OrganizationComponent,
    Unit,
)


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
        fields = [
            "id",
            "name",
            "description",
            "manufacturer",
            "manufacturer_part_number",
            "category",
            "unit",
            "technical_parameters",
            "product_url",
        ]


class OrganizationComponentSerializer(serializers.ModelSerializer):
    reference_component = serializers.PrimaryKeyRelatedField(
        queryset=Component.objects.all(), required=False, allow_null=True
    )
    technical_parameters = serializers.JSONField(required=False)
    document_links = serializers.JSONField(required=False)

    class Meta:
        model = OrganizationComponent
        fields = [
            "id",
            "reference_component",
            "name",
            "description",
            "manufacturer_name",
            "manufacturer_part_number",
            "category_name",
            "unit_symbol",
            "technical_parameters",
            "product_url",
            "document_links",
            "private_notes",
            "archived_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "archived_at", "created_at", "updated_at"]

    def validate(self, attrs):
        if self.instance and not attrs:
            raise serializers.ValidationError("Podaj co najmniej jedno pole do zmiany.")
        for field in (
            "name",
            "manufacturer_name",
            "manufacturer_part_number",
            "category_name",
            "unit_symbol",
            "private_notes",
        ):
            if field in attrs and isinstance(attrs[field], str):
                attrs[field] = attrs[field].strip()
        if "name" in attrs and not attrs["name"]:
            raise serializers.ValidationError({"name": "Nazwa komponentu jest wymagana."})
        if "technical_parameters" in attrs and not isinstance(attrs["technical_parameters"], dict):
            raise serializers.ValidationError(
                {"technical_parameters": "Parametry muszą być obiektem JSON."}
            )
        if "document_links" in attrs:
            links = attrs["document_links"]
            if not isinstance(links, list) or len(links) > 20:
                raise serializers.ValidationError(
                    {"document_links": "Podaj maksymalnie 20 linków do dokumentacji."}
                )
            validated_links = []
            for link in links:
                if (
                    not isinstance(link, dict)
                    or set(link) - {"title", "url"}
                    or not isinstance(link.get("title"), str)
                    or not isinstance(link.get("url"), str)
                ):
                    raise serializers.ValidationError(
                        {"document_links": "Każdy wpis wymaga nazwy i bezpiecznego adresu HTTPS."}
                    )
                title = link["title"].strip()
                url = link["url"].strip()
                try:
                    parsed_url = urlsplit(url)
                    URLValidator(schemes=["https"])(url)
                except (DjangoValidationError, ValueError) as exc:
                    raise serializers.ValidationError(
                        {"document_links": "Każdy wpis wymaga poprawnego adresu HTTPS."}
                    ) from exc
                if (
                    not title
                    or len(title) > 120
                    or len(url) > 500
                    or parsed_url.username
                    or parsed_url.password
                ):
                    raise serializers.ValidationError(
                        {
                            "document_links": (
                                "Nazwa musi mieć do 120 znaków, a adres HTTPS do 500 znaków "
                                "bez danych logowania."
                            )
                        }
                    )
                validated_links.append({"title": title, "url": url})
            attrs["document_links"] = validated_links
        return attrs
