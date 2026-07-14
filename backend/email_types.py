"""Tipo email condiviso che non rifiuta domini interni/di test (es. .local,
.test) come fa pydantic.EmailStr: quella usa email_validator, che rifiuta i
TLD "special-use" (RFC 6761) in modo incondizionato, non disattivabile via
check_deliverability. Necessario perché la dashboard è uno strumento interno
dove email come admin@test.local sono legittime (vedi dashboard_admins)."""
import re
from typing import Annotated

from pydantic import AfterValidator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate(value: str) -> str:
    value = value.strip()
    if not _EMAIL_RE.match(value):
        raise ValueError("value is not a valid email address")
    return value.lower()


Email = Annotated[str, AfterValidator(_validate)]
