"""Package exports and compatibility shims for Bintu.

This module makes the public Bintu package surface explicit and keeps legacy imports stable while the modular architecture is being adopted.

Important boundaries, invariants, and compatibility notes are documented here so the module stays focused on its owned behavior without drifting into unrelated routing or storage concerns.
"""

from bintu.metering.models import UsageEvent
from bintu.metering.service import record_usage_event

__all__ = [
    "UsageEvent",
    "record_usage_event",
]
