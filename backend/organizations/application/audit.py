from organizations.models import AuditLog, Organization
from users.models import User


def record_event(
    *,
    organization: Organization,
    actor: User | None,
    action: str,
    target_type: str,
    target_id: str,
    metadata: dict | None = None,
) -> AuditLog:
    return AuditLog.objects.create(
        organization=organization,
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        metadata=metadata or {},
    )
