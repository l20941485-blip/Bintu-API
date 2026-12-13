import io
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI, HTTPException
from starlette.requests import Request

from bintu.security import auth

SUPABASE_URL = "https://example.supabase.co"
ISSUER = f"{SUPABASE_URL}/auth/v1"
USER_ID = "11111111-2222-3333-4444-555555555555"
SETTINGS = SimpleNamespace(supabase_url=SUPABASE_URL, supabase_anon_key="anon-key")


def _request(token: str) -> Request:
    return Request(
        {
            "type": "http",
            "app": FastAPI(),
            "method": "GET",
            "path": "/",
            "scheme": "https",
            "server": ("testserver", 443),
            "query_string": b"",
            "headers": [(b"authorization", f"Bearer {token}".encode())],
        }
    )


def _claims(**overrides):
    claims = {
        "sub": USER_ID,
        "aud": "authenticated",
        "iss": ISSUER,
        "exp": int(time.time()) + 3600,
    }
    claims.update(overrides)
    return claims


def _unauthorized() -> HTTPError:
    return HTTPError(f"{SUPABASE_URL}/auth/v1/user", 401, "Unauthorized", {}, io.BytesIO(b"{}"))


class LocalJwtVerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private_key = ec.generate_private_key(ec.SECP256R1())
        cls.other_key = ec.generate_private_key(ec.SECP256R1())

    def setUp(self):
        auth._confirmed_users.clear()
        auth._jwks_clients.clear()
        stub = SimpleNamespace(
            get_signing_key_from_jwt=lambda token: SimpleNamespace(
                key=self.private_key.public_key()
            )
        )
        patcher = patch.object(auth, "_jwks_client", return_value=stub)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _token(self, key=None, algorithm="ES256", **overrides):
        return jwt.encode(
            _claims(**overrides),
            key or self.private_key,
            algorithm=algorithm,
            headers={"kid": "test-key"},
        )

    def test_valid_token_returns_subject(self):
        self.assertEqual(
            auth._locally_verified_subject(self._token(), SUPABASE_URL), USER_ID
        )

    def test_untrusted_tokens_return_none(self):
        cases = {
            "expired": self._token(exp=int(time.time()) - 10),
            "wrong key": self._token(key=self.other_key),
            "wrong audience": self._token(aud="anon"),
            "wrong issuer": self._token(iss="https://evil.example/auth/v1"),
            "missing subject": jwt.encode(
                {k: v for k, v in _claims().items() if k != "sub"},
                self.private_key,
                algorithm="ES256",
            ),
            "legacy HS256": jwt.encode(
                _claims(), "x" * 48, algorithm="HS256", headers={"kid": "test-key"}
            ),
            "garbage": "not.a.jwt",
        }
        for name, token in cases.items():
            with self.subTest(name):
                self.assertIsNone(auth._locally_verified_subject(token, SUPABASE_URL))

    def test_jwks_failure_returns_none(self):
        def boom(token):
            raise jwt.PyJWKClientError("unreachable")

        with patch.object(
            auth, "_jwks_client", return_value=SimpleNamespace(get_signing_key_from_jwt=boom)
        ):
            self.assertIsNone(auth._locally_verified_subject(self._token(), SUPABASE_URL))

    def test_confirmed_user_skips_network(self):
        auth._remember_email_confirmed(USER_ID)
        with patch.object(auth, "urlopen", side_effect=AssertionError("network used")):
            result = auth.verify_supabase_user(_request(self._token()), SETTINGS)
        self.assertEqual(result, USER_ID)

    def test_unconfirmed_user_still_asks_supabase(self):
        with patch.object(auth, "urlopen", side_effect=_unauthorized()) as opened:
            with self.assertRaises(HTTPException):
                auth.verify_supabase_user(_request(self._token()), SETTINGS)
        opened.assert_called_once()

    def test_expired_token_never_uses_fast_path(self):
        auth._remember_email_confirmed(USER_ID)
        token = self._token(exp=int(time.time()) - 10)
        with patch.object(auth, "urlopen", side_effect=_unauthorized()) as opened:
            with self.assertRaises(HTTPException):
                auth.verify_supabase_user(_request(token), SETTINGS)
        opened.assert_called_once()

    def test_wrong_key_never_uses_fast_path(self):
        auth._remember_email_confirmed(USER_ID)
        token = self._token(key=self.other_key)
        with patch.object(auth, "urlopen", side_effect=_unauthorized()) as opened:
            with self.assertRaises(HTTPException):
                auth.verify_supabase_user(_request(token), SETTINGS)
        opened.assert_called_once()

    def test_confirmation_cache_expires(self):
        auth._remember_email_confirmed(USER_ID)
        self.assertTrue(auth._email_confirmed_recently(USER_ID))
        later = time.monotonic() + auth._EMAIL_CONFIRMED_TTL_SECONDS + 1
        with patch.object(auth.time, "monotonic", return_value=later):
            self.assertFalse(auth._email_confirmed_recently(USER_ID))

    def test_confirmation_cache_is_bounded(self):
        for index in range(auth._EMAIL_CONFIRMED_MAX_ENTRIES + 5):
            auth._remember_email_confirmed(f"user-{index}")
        self.assertLessEqual(len(auth._confirmed_users), auth._EMAIL_CONFIRMED_MAX_ENTRIES)


if __name__ == "__main__":
    unittest.main()
