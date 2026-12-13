"""Command-line interface for running and inspecting the Bintu API service."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

import uvicorn

from bintu.identity.service import IdentityService
from bintu.identity.supabase import SupabaseAPIKeyRepository
from bintu.settings import Settings
from supabase import create_client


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

    subparsers.add_parser(
        "check-config",
        help="Print non-secret effective configuration summary.",
    )
    issue_api_key_parser = subparsers.add_parser(
        "issue-api-key",
        help="Generate and register a Bintu API key for a Supabase user.",
    )
    issue_api_key_parser.add_argument(
        "--scope",
        action="append",
        default=[],
        choices=sorted(_API_KEY_SCOPES),
        dest="scopes",
        help="Scope to grant; repeat for several. Keys without scopes are read-only.",
    )
    issue_api_key_parser.add_argument(
        "--organization-id",
        default=None,
        help="Bind the key to one organization (optional).",
    )
    issue_api_key_parser.add_argument(
        "--user-id",
        required=True,
        help="Supabase user UUID that will own the API key.",
    )
    issue_api_key_parser.add_argument(
        "--name",
        required=True,
        help="Human-readable name for the API key.",
    )
    revoke_api_key_parser = subparsers.add_parser(
        "revoke-api-key",
        help="Revoke a Bintu API key by id.",
    )
    revoke_api_key_parser.add_argument("--user-id", required=True)
    revoke_api_key_parser.add_argument("--api-key-id", required=True)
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



_API_KEY_SCOPES = ("knowledge:read", "knowledge:write")


def _issue_api_key(
    user_id: str,
    name: str,
    scopes: tuple[str, ...] = (),
    organization_id: str | None = None,
) -> int:
    settings = Settings.from_env()

    if not settings.supabase_url or not settings.supabase_service_role_key:
        print(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be configured.",
            file=sys.stderr,
        )
        return 2

    client = create_client(
        settings.supabase_url,
        settings.supabase_service_role_key,
    )
    service = IdentityService(SupabaseAPIKeyRepository(client))

    issued = asyncio.run(
        service.create_api_key(
            user_id=user_id,
            name=name,
            scopes=scopes,
            organization_id=organization_id,
        )
    )

    print("Bintu API key created.")
    print(f"api_key_id: {issued.api_key_id}")
    print(f"scopes: {', '.join(scopes) if scopes else 'none (read-only)'}")
    print(f"organization_id: {organization_id or 'unbound'}")
    print("Copy this secret now; it will not be shown again:")
    print(issued.secret)
    return 0


def _revoke_api_key(user_id: str, api_key_id: str) -> int:
    settings = Settings.from_env()

    if not settings.supabase_url or not settings.supabase_service_role_key:
        print(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be configured.",
            file=sys.stderr,
        )
        return 2

    client = create_client(
        settings.supabase_url,
        settings.supabase_service_role_key,
    )
    service = IdentityService(SupabaseAPIKeyRepository(client))
    revoked = asyncio.run(
        service.revoke_api_key(user_id=user_id, api_key_id=api_key_id)
    )

    if not revoked:
        print(
            "No active API key matched that user and key id.",
            file=sys.stderr,
        )
        return 1

    print(f"Bintu API key revoked: {api_key_id}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "check-config":
        settings = Settings.from_env()
        print(json.dumps(_config_summary(settings), indent=2))
        return 0

    if args.command == "issue-api-key":
        return _issue_api_key(
            args.user_id,
            args.name,
            tuple(dict.fromkeys(args.scopes)),
            args.organization_id,
        )

    if args.command == "revoke-api-key":
        return _revoke_api_key(args.user_id, args.api_key_id)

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
    sys.exit(main())
