from django.core.management.base import BaseCommand

from platform_administration.project_purge import clear_purged_project_storage
from projects.models import ProjectPurgeRecord


class Command(BaseCommand):
    help = "Retry removal of private storage for permanently deleted projects."

    def handle(self, *args, **options):
        for record_id in ProjectPurgeRecord.objects.filter(storage_cleared=False).values_list(
            "pk", flat=True
        ):
            clear_purged_project_storage(record_id=record_id)
        remaining = ProjectPurgeRecord.objects.filter(storage_cleared=False).count()
        self.stdout.write(f"Pending project storage cleanups: {remaining}")
