from django.contrib import admin

from projects.models import MachineNode, NodeTemplate, Project, ProjectMembership


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "organization", "status", "archived_at", "updated_at")
    list_filter = ("status", "organization")
    search_fields = ("code", "name", "customer_name")
    readonly_fields = ("id", "version", "created_at", "updated_at")


@admin.register(ProjectMembership)
class ProjectMembershipAdmin(admin.ModelAdmin):
    list_display = ("project", "user", "role", "is_active")
    list_filter = ("role", "is_active")
    search_fields = ("project__code", "user__email")


@admin.register(MachineNode)
class MachineNodeAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "project", "parent", "technical_tag", "is_archived")
    list_filter = ("kind", "is_archived")
    search_fields = ("name", "technical_tag", "project__code")


@admin.register(NodeTemplate)
class NodeTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "organization", "version", "updated_at")
    search_fields = ("name", "organization__name")
