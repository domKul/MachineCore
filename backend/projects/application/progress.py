from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Count, Q

from projects.models import Folder, Project, Task


def progress_values(*, completed: int, total: int) -> dict:
    percent = 0
    if total:
        percent = int(
            (Decimal(completed * 100) / Decimal(total)).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
    return {
        "tasks_completed": completed,
        "tasks_total": total,
        "progress_percent": percent,
    }


def folder_progress(folder: Folder) -> dict:
    totals = Task.objects.filter(folder=folder, is_archived=False).aggregate(
        total=Count("id"), completed=Count("id", filter=Q(is_completed=True))
    )
    return progress_values(completed=totals["completed"], total=totals["total"])


def project_progress(project: Project) -> dict:
    totals = Task.objects.filter(
        project=project, folder__is_archived=False, is_archived=False
    ).aggregate(total=Count("id"), completed=Count("id", filter=Q(is_completed=True)))
    return progress_values(completed=totals["completed"], total=totals["total"])
