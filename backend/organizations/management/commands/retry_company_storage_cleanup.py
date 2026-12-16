from django.core.management.base import BaseCommand

from organizations.models import CompanyPurgeRecord
from platform_administration.company_purge import clear_purged_company_storage


class Command(BaseCommand):
    help = "Retry removal of private storage for permanently deleted companies."

    def handle(self, *args, **options):
        for record_id in CompanyPurgeRecord.objects.filter(storage_cleared=False).values_list(
            "pk", flat=True
        ):
            clear_purged_company_storage(record_id=record_id)
        remaining = CompanyPurgeRecord.objects.filter(storage_cleared=False).count()
        self.stdout.write(f"Pending company storage cleanups: {remaining}")
