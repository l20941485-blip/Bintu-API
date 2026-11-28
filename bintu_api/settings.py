"""Configuration settings for the Bintu API service.

This module owns runtime configuration, defaults, and validation without mixing in route behavior or extraction logic.

Important boundaries, invariants, and compatibility notes are documented here so the module stays focused on its owned behavior without drifting into unrelated routing or storage concerns.
"""

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


logger = logging.getLogger("bintu_api.settings")


DEFAULT_CACHE_TTL_SECONDS = 86400
ROBOTS_MODES = ("enforce", "warn", "off")
QUALITY_POLICIES = ("observe", "warn", "enforce")


def _bool_env(name: str, default: bool = False) -> bool:
    """Read a boolean environment flag; only an explicit true enables it.


    Anything else (empty, typo, "1", "yes") stays disabled so a mis-set
    value cannot accidentally boot Chromium on free-tier infra.
    """
    return os.getenv(name, "").strip().lower() == "true"


def _bounded_int_env(name: str, default: int, minimum: int, maximum: int) -> int:
    """Read an integer environment override, falling back to the default.


    ``create_app()`` runs at import time, so an unparseable or nonsensical value
    would crash-loop the container instead of serving traffic; a bad override
    therefore degrades to the default with a warning rather than raising.
    """
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        logger.warning("invalid_env_value name=%s value=%r using_default=%d", name, raw, default)
        return default
    if not minimum <= value <= maximum:
        logger.warning(
            "out_of_range_env_value name=%s value=%d allowed=%d..%d using_default=%d",
            name,
            value,
            minimum,
            maximum,
            default,
        )
        return default
    return value


def _quality_policy_env() -> str:
    """QUALITY_POLICY: observe (default) | warn | enforce. Unknown values fall back to observe."""
    raw = os.getenv("QUALITY_POLICY", "").strip().lower()
    if not raw:
        return "observe"
    if raw not in QUALITY_POLICIES:
        logger.warning("invalid_env_value name=QUALITY_POLICY value=%r using_default=observe", raw)
        return "observe"
    return raw


def _robots_mode_env() -> str:
    """ROBOTS_MODE: enforce (default) | warn | off. Unknown values fall back to enforce."""
    raw = os.getenv("ROBOTS_MODE", "").strip().lower()
    if not raw:
        return "enforce"
    if raw not in ROBOTS_MODES:
        logger.warning("invalid_env_value name=ROBOTS_MODE value=%r using_default=enforce", raw)
        return "enforce"
    return raw


def _https_to_http_redirect_allowed_domains_env() -> frozenset[str]:
    """Read a comma-separated allowlist of registrable domains.

    Empty or malformed entries are ignored. The allowlist is empty by default,
    so HTTPS-to-HTTP redirects remain rejected unless explicitly configured.
    """
    raw = os.getenv(
        "BINTU_HTTPS_TO_HTTP_REDIRECT_ALLOWED_DOMAINS",
        "",
    )
    domains = set()

    for item in raw.split(","):
        domain = item.strip().lower().rstrip(".")
        if not domain:
            continue
        if not domain or "." not in domain:
            logger.warning(
                "invalid_https_downgrade_allowlist_domain domain=%r",
                domain,
            )
            continue
        if any(character in domain for character in "/\\:?#@"):
            logger.warning(
                "invalid_https_downgrade_allowlist_domain domain=%r",
                domain,
            )
            continue
        if not all(character.isalnum() or character in "-._" for character in domain):
            logger.warning(
                "invalid_https_downgrade_allowlist_domain domain=%r",
                domain,
            )
            continue
        if domain.startswith("-") or domain.endswith("-"):
            logger.warning(
                "invalid_https_downgrade_allowlist_domain domain=%r",
                domain,
            )
            continue
        if ".." in domain:
            logger.warning(
                "invalid_https_downgrade_allowlist_domain domain=%r",
                domain,
            )
            continue
        domains.add(domain)

    return frozenset(domains)


def _quality_policy_mode_env() -> str:
    """QUALITY_POLICY_MODE: observe (default) | warn | enforce."""
    raw = os.getenv("QUALITY_POLICY_MODE", "").strip().lower()
    if not raw:
        return "observe"
    if raw in ("observe", "warn", "enforce"):
        return raw
    logger.warning(
        "invalid_env_value name=QUALITY_POLICY_MODE value=%r using_default=observe",
        raw,
    )
    return "observe"


def _quality_float_0_1_env(name: str, default: float = 0.0) -> float:
    """Read a float in [0.0, 1.0] from env, falling back safely to default."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        logger.warning("invalid_env_value name=%s value=%r using_default=%s", name, raw, default)
        return default
    if not (0.0 <= value <= 1.0):
        logger.warning(
            "out_of_range_env_value name=%s value=%s allowed=0.0..1.0 using_default=%s",
            name,
            value,
            default,
        )
        return default
    return value


@dataclass(frozen=True)
class Settings:
    api_key: str
    rapidapi_proxy_secret: str
    # Optional second key accepted ONLY on the MCP surfaces (/mcp, /mcp/tools*).
    # Exists so connectors that store a static X-API-Key header (e.g. Claude
    # custom connectors) get a shareable, independently rotatable credential
    # that can never unlock the REST routes or /metrics.
    mcp_api_key: str = ""
    rag_api_key_owners_json: str = ""
    rag_default_owner: str = ""
    rag_jwt_secret: str = ""
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    request_timeout_seconds: float = 10.0
    max_redirects: int = 5
    max_html_bytes: int = 1024 * 1024
    max_text_characters: int = 6000
    rate_limit_requests: int = 60
    rate_limit_window_seconds: int = 60
    cache_ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS
    redis_url: str = ""
    # Canonical upgrade URL embedded in 401 -32001 data so agents print a
    # clickable subscribe link in-chat. Override with BINTU_UPGRADE_URL.
    # No tier caps are enforced in code; dashboards own quota.
    upgrade_url: str = "https://mcpize.com"
    oauth_resource_url: str = ""
    oauth_authorization_servers: str = ""
    # Keep JavaScript rendering disabled until browser connection targeting,
    # redirects, and subresource requests are hardened and tested.
    # Paid infrastructure does not resolve its DNS-rebinding risk.
    # See SECURITY.md; Chromium also adds startup latency and RAM costs.
    render_js_enabled: bool = False
    # REQUIRE_AUTH=true forbids the open-dev early return in verify_api_access:
    # if both secrets are empty the service answers 500 auth_misconfiguration
    # instead of accepting unauthenticated traffic. Read in from_env (not as a
    # field default) so the value resolves per-app-creation like
    # render_js_enabled, keeping tests that patch os.environ deterministic.
    require_auth: bool = False
    service_title: str = "Bintu Data Extraction API"
    service_version: str = "1.4.0"
    # BintuBot identity (RFC 9309 / honest User-Agent). Leave empty until a real
    # info page and contact exist; the User-Agent then simply omits them.
    # Set BOT_INFO_URL and CONTACT_EMAIL in the environment.
    bot_info_url: str = ""
    contact_email: str = ""
    # robots.txt handling: enforce (default) blocks disallowed fetches, warn only
    # reports, off skips the check. Cache TTL is in seconds (0..86400).
    robots_mode: str = "enforce"
    quality_policy: str = "observe"
    robots_cache_ttl_seconds: int = 3600
    https_to_http_redirect_allowed_domains: frozenset[str] = frozenset()
    # Comma-separated extra browser origins allowed to send credentialed
    # cross-origin requests. The MCPize gateway origin below is always allowed;
    # this setting exists so operators can add their own dashboards without a
    # code change. A wildcard-plus-credentials CORS policy would let any web
    # page act on a visitor's behalf, so the list is explicit (C3).
    cors_allowed_origins: str = ""
    # Comma-separated extra TCP ports the fetcher may connect to, in addition
    # to the default ports 80/443. Any other explicit port is rejected at
    # parse time so the service cannot be used as a public host/port probe
    # (S8). Override with ALLOWED_PORTS.
    allowed_ports: str = ""
    quality_policy_mode: str = "observe"
    quality_minimum_score: float = 0.0
    quality_min_extracted_tokens: int = 0
    quality_min_yield_ratio: float = 0.0
    service_description: str = (
        "Extract readable text from public HTML pages. JavaScript rendering is "
        "disabled unless explicitly enabled. Responses are bounded, requests are "
        "rate-limited, and outbound connections are validated against public IP addresses."
    )

    # Origins always permitted via CORS: the MCPize gateway that fronts /mcp.
    CORS_GATEWAY_ORIGINS: ClassVar[tuple[str, ...]] = ("https://bintu-web-reader.mcpize.run",)

    def cors_origin_allowlist(self) -> tuple[str, ...]:
        """Origins allowed to make credentialed cross-origin requests."""
        extras = tuple(origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip())
        return self.CORS_GATEWAY_ORIGINS + extras

    def allowed_port_set(self) -> frozenset[int]:
        """TCP ports the fetcher may connect to: 80/443 plus ALLOWED_PORTS."""
        ports = {80, 443}
        for raw in self.allowed_ports.split(","):
            raw = raw.strip()
            if not raw:
                continue
            try:
                port = int(raw)
            except ValueError:
                logger.warning("invalid_allowed_port value=%r ignored", raw)
                continue
            if 1 <= port <= 65535:
                ports.add(port)
            else:
                logger.warning("out_of_range_allowed_port value=%r ignored", raw)
        return frozenset(ports)

    @classmethod
    def from_env(cls) -> "Settings":
        settings = cls(
            api_key=os.getenv("API_KEY", "").strip(),
            rapidapi_proxy_secret=os.getenv("RAPIDAPI_PROXY_SECRET", "").strip(),
            mcp_api_key=os.getenv("MCP_API_KEY", "").strip(),
            rag_api_key_owners_json=(os.getenv("RAG_API_KEY_OWNERS_JSON") or os.getenv("RAG_API_KEY_OWNERS") or "").strip(),
            rag_default_owner=os.getenv("RAG_DEFAULT_OWNER", "").strip(),
            rag_jwt_secret=os.getenv("RAG_JWT_SECRET", "").strip(),
            supabase_url=os.getenv("SUPABASE_URL", "").strip().rstrip("/"),
            supabase_anon_key=os.getenv("SUPABASE_ANON_KEY", "").strip(),
            supabase_service_role_key=os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip(),
            cache_ttl_seconds=_bounded_int_env(
                "CACHE_TTL_SECONDS", DEFAULT_CACHE_TTL_SECONDS, minimum=0, maximum=86400
            ),
            redis_url=os.getenv("REDIS_URL", "").strip(),
            upgrade_url=os.getenv("BINTU_UPGRADE_URL", "https://mcpize.com").strip() or "https://mcpize.com",
            oauth_resource_url=os.getenv("OAUTH_RESOURCE_URL", "").strip().rstrip("/"),
            oauth_authorization_servers=os.getenv("OAUTH_AUTHORIZATION_SERVERS", "").strip(),
            render_js_enabled=_bool_env("RENDER_JS_ENABLED", default=False),
            require_auth=_bool_env("REQUIRE_AUTH", default=False),
            https_to_http_redirect_allowed_domains=_https_to_http_redirect_allowed_domains_env(),
            bot_info_url=os.getenv("BOT_INFO_URL", "").strip(),
            contact_email=os.getenv("CONTACT_EMAIL", "").strip(),
            robots_mode=_robots_mode_env(),
            robots_cache_ttl_seconds=_bounded_int_env("ROBOTS_CACHE_TTL_SECONDS", 3600, minimum=0, maximum=86400),
            cors_allowed_origins=os.getenv("CORS_ALLOWED_ORIGINS", "").strip(),
            allowed_ports=os.getenv("ALLOWED_PORTS", "").strip(),
            quality_policy_mode=_quality_policy_mode_env(),
            quality_minimum_score=_quality_float_0_1_env("QUALITY_MINIMUM_SCORE", 0.0),
            quality_min_extracted_tokens=_bounded_int_env("QUALITY_MIN_EXTRACTED_TOKENS", 0, minimum=0, maximum=100000),
            quality_min_yield_ratio=_quality_float_0_1_env("QUALITY_MIN_YIELD_RATIO", 0.0),
        )
        if settings.render_js_enabled:
            logger.warning(
                "RENDER_JS_ENABLED is true: JavaScript rendering boots Chromium (2-4s startup, "
                "extra RAM) and its DNS validation is not yet pinned to the connection. "
                "Keep it off on free-tier infrastructure."
            )
        if not settings.bot_info_url or not settings.contact_email:
            logger.warning(
                "BOT_INFO_URL or CONTACT_EMAIL is empty: the BintuBot User-Agent will not "
                "identify an info page or contact. Set both in the environment."
            )
        return settings
