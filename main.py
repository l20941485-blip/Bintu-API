import asyncio
import logging
import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from bintu.api.discovery import router as discovery_router
from bintu.api.routes import router
from bintu.api.routes.auth import router as auth_router
from bintu.control.health import router as control_health_router
from bintu.extraction.cache_store import verify_scrape_cache_schema
from bintu.integrations.supabase import DATABASE_TIMEOUT_SECONDS, close_supabase_client, create_supabase_client
from bintu.mcp import router as mcp_router
from bintu.mcp.streamable import router as mcp_streamable_router
from bintu.middleware.usage import UsageMeteringMiddleware
from bintu.observability import RequestObservabilityMiddleware, metrics_response
from bintu.rag import rerank
from bintu.reader.routes import router as reader_router
from bintu.reader.store import SnapshotStore
from bintu.scraper.cache import build_html_cache
from bintu.security.auth import verify_api_access
from bintu.security.rate_limit import create_rate_limiter
from bintu.settings import Settings
from bintu.storage.factory import StorageFactory
from bintu.storage.postgres import PostgresClient

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

# Prevent httpx/httpcore INFO logs from writing full upstream or Supabase
# query URLs (including scraped target URLs) into Render logs.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


def create_app(settings: Settings | None = None, *, strict_startup: bool = False) -> FastAPI:
    app_settings = settings or Settings.from_env()
    if strict_startup:
        problems = app_settings.startup_problems()
        if problems:
            raise RuntimeError("Invalid configuration: " + "; ".join(problems))

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        try:
            application.state.supabase_client = await asyncio.wait_for(
                create_supabase_client(app_settings),
                timeout=DATABASE_TIMEOUT_SECONDS,
            )
            application.state.storage = (
                StorageFactory(application.state.supabase_client)
                if application.state.supabase_client is not None
                else None
            )
        except Exception as error:
            logging.getLogger("bintu.database").warning(
                "supabase_client_initialization_failed error_type=%s",
                type(error).__name__,
            )
            application.state.supabase_client = None
            application.state.storage = None

        if application.state.supabase_client is not None:
            try:
                application.state.scrape_cache_schema = await asyncio.wait_for(
                    verify_scrape_cache_schema(application.state.supabase_client),
                    timeout=DATABASE_TIMEOUT_SECONDS,
                )
            except Exception as error:
                logging.getLogger("bintu.database").warning(
                    "scrape_cache_schema_verification_failed error_type=%s",
                    type(error).__name__,
                )
                application.state.scrape_cache_schema = {
                    "ok": False,
                    "checked_columns": 0,
                    "missing_columns": [],
                    "error": type(error).__name__,
                }
        if rerank.rerank_enabled():
            application.state.rerank_warmup = asyncio.create_task(
                asyncio.to_thread(rerank.warm_up)
            )
        try:
            yield
        finally:
            client = application.state.supabase_client
            if client is not None:
                try:
                    await asyncio.wait_for(
                        close_supabase_client(client),
                        timeout=DATABASE_TIMEOUT_SECONDS,
                    )
                except Exception as error:
                    logging.getLogger("bintu.database").warning(
                        "supabase_client_close_failed error_type=%s",
                        type(error).__name__,
                    )
                # PostgresClient holds its own connection pool; close it on
                # shutdown. Supabase clients have no close hook here.
                if isinstance(client, PostgresClient):
                    try:
                        await asyncio.wait_for(
                            client.close(),
                            timeout=DATABASE_TIMEOUT_SECONDS,
                        )
                    except Exception as error:
                        logging.getLogger("bintu.database").warning(
                            "postgres_client_close_failed error_type=%s",
                            type(error).__name__,
                        )

    application = FastAPI(
        title=app_settings.service_title,
        description=app_settings.service_description,
        version=app_settings.service_version,
        license_info={"name": "MIT", "url": "https://opensource.org/licenses/MIT"},
        lifespan=lifespan,
        docs_url="/docs" if app_settings.expose_api_docs else None,
        redoc_url="/redoc" if app_settings.expose_api_docs else None,
        openapi_url="/openapi.json" if app_settings.expose_api_docs else None,
    )
    # /docs Authorize button: Security(api_key_scheme) / Security(bearer_scheme)
    # dependencies on the scrape routes (bintu.api.routes / bintu.mcp) make
    # FastAPI emit components.securitySchemes (named ApiKeyAuth / BearerAuth)
    # plus the per-operation security arrays, so Swagger UI offers "Authorize".
    # Runtime auth is unchanged - verify_api_access / verify_supabase_user
    # still enforce the actual credentials; the schemes are auto_error=False
    # documentation markers only.
    # CORSMiddleware is added before RequestObservabilityMiddleware, which makes
    # observability the outermost layer: every request/response (including
    # gateway pre-flights) is still logged and metered, while CORS answers
    # pre-flight OPTIONS with the proper headers before routing/auth run.
    # NOTE: allow_origins=["*"] cannot pair with allow_credentials=True (the
    # CORS spec forbids a wildcard with credentials, and Starlette refuses to
    # send Access-Control-Allow-Origin in that combo). allow_origin_regex=".*"
    # was previously used as a workaround, but that combination effectively
    # reflected ANY origin while still allowing credentials, so any web page
    # could make credentialed calls from a visitor's browser. The policy is now
    # an explicit allowlist (MCPize gateway plus CORS_ALLOWED_ORIGINS).
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(app_settings.cors_origin_allowlist()),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.state.settings = app_settings
    application.state.rate_limiter = create_rate_limiter(app_settings)
    application.state.cache = build_html_cache(app_settings.cache_ttl_seconds, app_settings.max_html_bytes)
    application.state.supabase_client = None
    application.state.reader_store = SnapshotStore()
    application.add_middleware(UsageMeteringMiddleware)
    application.add_middleware(RequestObservabilityMiddleware)

    @application.middleware("http")
    async def enforce_http_request_limits(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > app_settings.max_request_body_bytes:
                    return JSONResponse(
                        status_code=413,
                        content={
                            "detail": {
                                "code": "request_too_large",
                                "message": "The request body exceeds the maximum allowed size.",
                                "hint": f"Maximum size is {app_settings.max_request_body_bytes} bytes.",
                            }
                        },
                    )
            except ValueError:
                pass
        try:
            return await asyncio.wait_for(
                call_next(request),
                timeout=app_settings.request_handler_timeout_seconds,
            )
        except TimeoutError:
            return JSONResponse(
                status_code=504,
                content={
                    "detail": {
                        "code": "request_timeout",
                        "message": "The request exceeded the server processing timeout.",
                        "hint": "Retry with a smaller request or later.",
                    }
                },
            )

    security_headers = {
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    }

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        for name, value in security_headers.items():
            response.headers.setdefault(name, value)
        return response

    application.include_router(discovery_router)
    application.include_router(router)
    application.include_router(auth_router)
    from bintu.api.routes.admin import router as admin_router
    from bintu.api.routes.admin_invites import router as admin_invites_router
    from bintu.api.routes.admin_privacy import router as admin_privacy_router

    application.include_router(admin_router)
    application.include_router(admin_invites_router)
    application.include_router(admin_privacy_router)
    application.include_router(reader_router)
    application.include_router(control_health_router)
    application.include_router(mcp_router)
    # Standard MCP Streamable HTTP endpoint (JSON-RPC 2.0 at POST /mcp) for
    # Claude connectors and Claude Code; hidden from /docs since it is not
    # plain REST and the legacy /mcp/tools helpers stay documented above.
    application.include_router(mcp_streamable_router)

    @application.get("/metrics", include_in_schema=False)
    def metrics(request: Request):
        # Operational telemetry: require the same credentials as the API so the
        # endpoint cannot be used to enumerate traffic on a public hostname.
        verify_api_access(request, app_settings)
        return metrics_response()

    @application.options("/", include_in_schema=False)
    def root_options():
        # Absorb external gateway health pings/pre-flights (e.g. MCPize)
        # that probe OPTIONS / before connecting; no auth required.
        return {"status": "ok", "supported_methods": ["GET", "POST", "OPTIONS"]}

    web_dist_dir = Path(__file__).resolve().parent / "web" / "dist"
    if web_dist_dir.is_dir():
        assets_dir = web_dist_dir / "assets"
        if assets_dir.is_dir():
            application.mount(
                "/assets",
                StaticFiles(directory=assets_dir),
                name="web-assets",
            )

        reserved_prefixes = (
            "api/",
            "mcp",
            "docs",
            "redoc",
            "openapi.json",
            "metrics",
            "health",
            "version",
        )
        resolved_dist = web_dist_dir.resolve()

        @application.api_route("/{full_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
        async def serve_spa(full_path: str):
            normalized = full_path.lstrip("/")
            if normalized == "mcp" or normalized.startswith(reserved_prefixes):
                raise HTTPException(status_code=404, detail="Not found")

            if normalized:
                candidate = (resolved_dist / normalized).resolve()
                if (
                    candidate.is_file()
                    and resolved_dist in candidate.parents
                ):
                    return FileResponse(candidate)

            index_file = resolved_dist / "index.html"
            if index_file.is_file():
                return FileResponse(index_file)

            raise HTTPException(status_code=404, detail="Not found")

    return application


app = create_app(strict_startup=os.getenv("BINTU_STRICT_STARTUP", "").strip().lower() == "true")
