"""Event-log read surface, mounted only when the log is on so an install without it has no endpoint at all.

An install without ``HQPTUNER_DEBUG_LOG`` has no such endpoint rather than an endpoint that answers empty. Nothing in
the UI links here; it is an operator's surface, and the file it reads is equally available to ``jq``.
"""

from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Depends

from hqptuner.api.deps import audit_of
from hqptuner.audit import AuditLog, AuditRecord

#: ``GET /api/audit``, built once for the life of the process. The route reads the log of the app it is asked through,
#: so one router serves every app; ``hqptuner.api.factory`` mounts its routes on an app only when that app's log is on.
router = APIRouter(prefix="/api")


@dataclass(frozen=True)
class AuditRecords:
    """``GET /api/audit``: the last ``limit`` audit records, newest last."""

    records: list[AuditRecord]


@router.get("/audit")
def records(audit: Annotated[AuditLog, Depends(audit_of)], limit: int = 200) -> AuditRecords:
    """Return the last ``limit`` audit records, newest last, read straight off the log file."""
    return AuditRecords(records=audit.tail(limit))
