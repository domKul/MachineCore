from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.db.models import Q
from django.http import Http404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from component_catalog.models import (
    Component,
    ComponentCategory,
    Manufacturer,
    OrganizationComponent,
    Unit,
)
from component_catalog.serializers import (
    CategorySerializer,
    ComponentSerializer,
    ManufacturerSerializer,
    OrganizationComponentSerializer,
    UnitSerializer,
)
from component_catalog.services import (
    archive_organization_component,
    create_organization_component,
    update_organization_component,
)
from identity.models import OrganizationRole
from identity.permissions import HasActiveOrganizationRole


class CatalogView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]

    def get(self, request, organization_id):
        query = request.query_params.get("q", "").strip()
        shared = Component.objects.select_related("manufacturer", "category", "unit")
        private = OrganizationComponent.objects.filter(
            organization=request.active_organization, archived_at__isnull=True
        )
        if query:
            shared = shared.filter(
                Q(name__icontains=query)
                | Q(manufacturer_part_number__icontains=query)
                | Q(manufacturer__name__icontains=query)
                | Q(category__name__icontains=query)
            )
            private = private.filter(
                Q(name__icontains=query)
                | Q(manufacturer_part_number__icontains=query)
                | Q(manufacturer_name__icontains=query)
                | Q(category_name__icontains=query)
            )
        return Response(
            {
                "manufacturers": ManufacturerSerializer(Manufacturer.objects.all(), many=True).data,
                "categories": CategorySerializer(ComponentCategory.objects.all(), many=True).data,
                "units": UnitSerializer(Unit.objects.all(), many=True).data,
                "shared_components": ComponentSerializer(shared.distinct()[:100], many=True).data,
                "components": OrganizationComponentSerializer(
                    private.distinct()[:100], many=True
                ).data,
            }
        )

    def post(self, request, organization_id):
        if request.active_membership.role not in {
            OrganizationRole.OWNER,
            OrganizationRole.ADMIN,
            OrganizationRole.PROJECT_MANAGER,
            OrganizationRole.ENGINEER,
            OrganizationRole.PROCUREMENT,
        }:
            return Response(
                {"detail": "Brak uprawnień do edycji katalogu."}, status=status.HTTP_403_FORBIDDEN
            )
        serializer = OrganizationComponentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            item = create_organization_component(
                organization=request.active_organization,
                actor=request.user,
                values=dict(serializer.validated_data),
            )
        except IntegrityError:
            return Response(
                {"detail": "Nie można zapisać komponentu."}, status=status.HTTP_409_CONFLICT
            )
        return Response(OrganizationComponentSerializer(item).data, status=status.HTTP_201_CREATED)


class OrganizationComponentDetailView(APIView):
    permission_classes = [IsAuthenticated, HasActiveOrganizationRole]

    def _get(self, request, component_id):
        item = OrganizationComponent.objects.filter(
            pk=component_id, organization=request.active_organization
        ).first()
        if item is None:
            raise Http404 from None
        return item

    def patch(self, request, organization_id, component_id):
        if request.active_membership.role not in {
            OrganizationRole.OWNER,
            OrganizationRole.ADMIN,
            OrganizationRole.PROJECT_MANAGER,
            OrganizationRole.ENGINEER,
            OrganizationRole.PROCUREMENT,
        }:
            return Response(
                {"detail": "Brak uprawnień do edycji katalogu."}, status=status.HTTP_403_FORBIDDEN
            )
        item = self._get(request, component_id)
        serializer = OrganizationComponentSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            item = update_organization_component(
                item_id=item.pk,
                organization=request.active_organization,
                actor=request.user,
                values=dict(serializer.validated_data),
            )
        except OrganizationComponent.DoesNotExist:
            raise Http404 from None
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages}, status=400)
        except IntegrityError:
            return Response(
                {"detail": "Komponent o tym producencie i MPN już istnieje."}, status=409
            )
        return Response(OrganizationComponentSerializer(item).data)

    def post(self, request, organization_id, component_id):
        if request.active_membership.role not in {
            OrganizationRole.OWNER,
            OrganizationRole.ADMIN,
            OrganizationRole.PROJECT_MANAGER,
            OrganizationRole.ENGINEER,
            OrganizationRole.PROCUREMENT,
        }:
            return Response(
                {"detail": "Brak uprawnień do edycji katalogu."}, status=status.HTTP_403_FORBIDDEN
            )
        item = self._get(request, component_id)
        try:
            item = archive_organization_component(
                item_id=item.pk, organization=request.active_organization, actor=request.user
            )
        except OrganizationComponent.DoesNotExist:
            raise Http404 from None
        return Response(OrganizationComponentSerializer(item).data)
