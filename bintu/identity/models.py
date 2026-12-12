"""Identity-owned domain types."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

IdentityType = Literal["user", "api_key", "service"]


@dataclass(frozen=True)
class Principal:
    user_id: str
    identity_type: IdentityType
    scopes: tuple[str, ...] = ()
    organization_id: str | None = None
    api_key_id: str | None = None
