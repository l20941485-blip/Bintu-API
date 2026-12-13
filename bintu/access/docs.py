"""The single definition of the public documentation access context."""

from __future__ import annotations

from bintu.access.models import AccessContext

DOCS_ACCESS_LABEL = "docs"
DOCS_SERVICE_USER_ID = "00000000-0000-0000-0000-000000000000"


def docs_access_context() -> AccessContext:
    """Server-built context: no organization, no collections, docs label only."""
    return AccessContext(
        user_id=DOCS_SERVICE_USER_ID,
        organization_id=None,
        role="service",
        permitted_collection_ids=(),
        permitted_access_labels=(DOCS_ACCESS_LABEL,),
    )
