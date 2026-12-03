from __future__ import annotations

import unittest

from bintu.identity.service import IdentityService
from bintu.security.api_keys import verify_bintu_api_key


class FakeAPIKeyRepository:
    async def insert_api_key(
        self,
        *,
        user_id: str,
        key_hash: str,
        name: str,
        scopes: tuple[str, ...],
    ) -> str:
        self.key_hash = key_hash
        self.user_id = user_id
        self.scopes = scopes
        return "key-1"

    async def revoke_api_key(self, *, user_id: str, api_key_id: str) -> bool:
        return user_id == "user-1" and api_key_id == "key-1"

    async def find_api_key(self, *, key_hash: str) -> dict[str, object] | None:
        if key_hash != getattr(self, "key_hash", None):
            return None
        return {
            "user_id": self.user_id,
            "scopes": list(self.scopes),
            "key_hash": self.key_hash,
        }


class IdentityServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_issues_only_hashes_and_resolves_api_key_principal(self) -> None:
        repository = FakeAPIKeyRepository()
        service = IdentityService(repository)

        issued = await service.create_api_key(
            user_id="user-1",
            name="Research client",
            scopes=("knowledge:read",),
        )
        verified = await verify_bintu_api_key(issued.secret, repository)
        principal = service.principal_for_api_key(
            verified.user_id,
            verified.scopes,
        )

        self.assertTrue(issued.secret.startswith("bintu_"))
        self.assertNotEqual(repository.key_hash, issued.secret)
        self.assertEqual(principal.user_id, "user-1")
        self.assertEqual(principal.identity_type, "api_key")
        self.assertEqual(principal.scopes, ("knowledge:read",))

    async def test_rejects_blank_user_identity(self) -> None:
        with self.assertRaises(ValueError):
            IdentityService.principal_for_user(" ")
