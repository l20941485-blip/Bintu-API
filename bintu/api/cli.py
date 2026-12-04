"""Command-line interface for running and inspecting the Bintu API service."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import uvicorn

from bintu.identity.service import IdentityService
from bintu.identity.supabase import SupabaseAPIKeyRepository
from bintu.settings import Settings


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bintu",
        description="Bintu Data Extraction API server and configuration CLI.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    serve_parser = subparsers.add_parser(
        "serve",
        help="Run the Bintu FastAPI server.",
    )
    serve_parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind host address (default: 127.0.0.1).",
    )
    serve_parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Bind TCP port (default: 8000).",
    )
    serve_parser.add_argument(
        "--reload",
        action="store_true",
        help="Enable auto-reload for local development.",
    )

    list_keys_parser = subparsers.add_parser(
        "list-api-keys",
        help="List API keys for a user.",
    )
    list_keys_parser.add_argument(
        "--user-id",
        required=True,
        help="User ID whose API keys should be listed.",
    )

    revoke_keys_parser = subparsers.add_parser(
        "revoke-api-key",
        help="Revoke an API key.",
    )
    revoke_keys_parser.add_argument(
        "--key-id",
        required=True,
        help="ID of the API key to revoke.",
    )
    revoke_keys_parser.add_argument(
        "--user-id",
        required=True,
        help="User ID that owns the API key.",
    )
    revoke_keys_parser.add_argument(
        "--yes",
        action="store_true",
        help="Confirm revocation.",
    )

    subparsers.add_parser(
        "check-config",
        help="Print non-secret effective configuration summary.",
    )
    return parser


def _config_summary(settings: Settings) -> dict[str, object]:
    return {
        "service_title": settings.service_title,
        "service_version": settings.service_version,
        "require_auth": settings.require_auth,
        "has_api_key": bool(settings.api_key),
        "has_bintu_mcp_api_key": bool(settings.bintu_mcp_api_key),
        "has_supabase_url": bool(settings.supabase_url),
        "has_supabase_anon_key": bool(settings.supabase_anon_key),
        "has_supabase_service_role_key": bool(settings.supabase_service_role_key),
        "oauth_resource_url": settings.oauth_resource_url,
        "oauth_authorization_servers": [
            item.strip()
            for item in settings.oauth_authorization_servers.split(",")
            if item.strip()
        ],
        "render_js_enabled": settings.render_js_enabled,
        "robots_mode": settings.robots_mode,
        "cache_ttl_seconds": settings.cache_ttl_seconds,
    }


def _identity_service() -> IdentityService:
    settings = Settings.from_env()

    if not (
        settings.supabase_url
        and settings.supabase_anon_key
        and settings.supabase_service_role_key
    ):
        raise SystemExit(
            "Supabase configuration is incomplete. Set SUPABASE_URL, "
            "SUPABASE_ANON_KEY, and SUPABASE_SERVICE_ROLE_KEY."
        )

    from supabase import create_client

    client = create_client(
        settings.supabase_url,
        settings.supabase_service_role_key,
    )
    return IdentityService(SupabaseAPIKeyRepository(client))



async def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "list-api-keys":
        service = _identity_service()
        keys = await service.list_api_keys(user_id=args.user_id)
        print(json.dumps({"keys": keys}, indent=2))
        return 0

    if args.command == "revoke-api-key":
        if not args.yes:
            print(
                "Refusing to revoke without --yes. "
                "Run again with --yes to confirm."
            )
            return 2

        service = _identity_service()
        revoked = await service.revoke_api_key(
            user_id=args.user_id,
            api_key_id=args.key_id,
        )
        print(json.dumps({"revoked": revoked}, indent=2))
        return 0

    if args.command == "check-config":
        settings = Settings.from_env()
        print(json.dumps(_config_summary(settings), indent=2))
        return 0

    if args.command == "serve":
        repo_root = str(Path(__file__).resolve().parents[2])
        if repo_root not in sys.path:
            sys.path.insert(0, repo_root)

        current_pythonpath = os.environ.get("PYTHONPATH", "")
        pythonpath_parts = [p for p in current_pythonpath.split(os.pathsep) if p]
        if repo_root not in pythonpath_parts:
            os.environ["PYTHONPATH"] = os.pathsep.join([repo_root, *pythonpath_parts])

        uvicorn.run(
            "main:app",
            host=args.host,
            port=args.port,
            reload=args.reload,
        )
        return 0

    return 1


if __name__ == "__main__":
    import asyncio

    sys.exit(asyncio.run(main()))
