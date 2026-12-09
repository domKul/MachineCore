from uuid import UUID

from audit.models import AuditLog


def record_audit(
    *,
    action: str,
    actor=None,
    organization=None,
    target=None,
    metadata: dict | None = None,
    request_id: UUID | None = None,
) -> AuditLog:
    return AuditLog.objects.create(
        action=action,
        actor=actor,
        organization=organization,
        target_type=target._meta.label_lower if target is not None else "",
        target_id=str(target.pk) if target is not None else "",
        metadata=metadata or {},
        request_id=request_id,
    )
