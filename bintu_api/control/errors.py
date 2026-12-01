"""Errors raised while loading or validating Control Plane metadata."""


class RegistryValidationError(ValueError):
    """A registry file is missing, malformed, or does not meet its schema."""


class UnknownToolError(LookupError):
    """A requested Control Plane tool name is not registered."""
