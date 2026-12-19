"""The public docs context is fixed and cannot reach tenant data."""

from __future__ import annotations

from bintu.access.docs import DOCS_SERVICE_USER_ID, docs_access_context


def test_docs_context_is_pinned() -> None:
    context = docs_access_context()
    assert context.user_id == DOCS_SERVICE_USER_ID
    assert context.organization_id is None
    assert context.role == "service"
    assert tuple(context.permitted_collection_ids) == ()
    assert tuple(context.permitted_access_labels) == ("docs",)


def test_docs_context_is_rebuilt_each_call() -> None:
    assert docs_access_context() == docs_access_context()
    assert docs_access_context() is not docs_access_context()
