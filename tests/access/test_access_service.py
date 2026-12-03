from __future__ import annotations

import unittest

from bintu.access.service import AccessService
from bintu.identity.models import Principal


class FakeAccessRepository:
    async def get_organization_role(
        self,
        *,
        user_id: str,
        organization_id: str,
    ) -> str | None:
        return "member" if user_id == "user-1" and organization_id == "org-1" else None

    async def list_accessible_collections(
        self,
        *,
        user_id: str,
        organization_id: str | None,
        organization_role: str | None,
    ) -> list[dict[str, object]]:
        if organization_id is None:
            return [{"collection_id": "personal-1", "access_labels": ["private"]}]
        return [{"collection_id": "collection-1", "access_labels": ["research"]}]


class AccessServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_authorizes_personal_use_without_tenant_ids(self) -> None:
        service = AccessService(FakeAccessRepository())

        decision = await service.authorize(
            Principal("user-1", "user"),
        )

        self.assertTrue(decision.allowed)
        self.assertIsNone(decision.organization_id)
        self.assertIsNone(decision.collection_id)
        self.assertEqual(decision.role, "personal")
        self.assertEqual(
            decision.access_context.permitted_collection_ids,
            ("personal-1",),
        )

    async def test_rejects_nonmember_and_unassigned_collection(self) -> None:
        service = AccessService(FakeAccessRepository())

        organization_decision = await service.authorize(
            Principal("other-user", "user"),
            organization_id="org-1",
        )
        collection_decision = await service.authorize(
            Principal("user-1", "user"),
            organization_id="org-1",
            collection_id="other-collection",
        )

        self.assertFalse(organization_decision.allowed)
        self.assertEqual(
            organization_decision.reason,
            "organization_membership_required",
        )
        self.assertFalse(collection_decision.allowed)
        self.assertEqual(
            collection_decision.reason,
            "collection_access_denied",
        )
