"""Errors raised while loading or validating Control Plane metadata."""

from dataclasses import dataclass


class RegistryValidationError(ValueError):
    """A registry file is missing, malformed, or does not meet its schema."""


class UnknownToolError(LookupError):
    """A requested Control Plane tool name is not registered."""


@dataclass(frozen=True)
class PublicErrorMetadata:
    """Stable public metadata for one centralized error code."""

    code: str
    user_message: str
    rest_status: int
    mcp_behavior: str
    retry_guidance: str
    log_severity: str
    client_correctable: bool
    public_safe: bool
