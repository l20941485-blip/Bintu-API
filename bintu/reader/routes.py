"""REST document reading; registered separately from legacy scrape routes."""

import asyncio
import hashlib
import logging
from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Request, Security
from pydantic import BaseModel, Field, StrictInt

from bintu.api.dependencies import authenticate_principal
from bintu.metering.models import UsageEvent
from bintu.metering.request_log import set_request_target
from bintu.metering.enforcement import enforce_entitlement
from bintu.metering.service import queue_usage_event
from bintu.reader.extraction import (
    ReaderDocumentEmpty,
    ReaderDocumentTooLarge,
    snapshot_from_document,
)
from bintu.reader.service import ReaderProvenance
from bintu.reader.store import SnapshotUnavailable, StoredPage
from bintu.scraper.fetcher import (
    PayloadTooLarge,
    TargetURLRejected,
    TooManyRedirects,
    UnsupportedContentEncoding,
    UnsupportedMediaType,
    UpstreamHTTPError,
    fetch_html_document,
)
from bintu.scraper.robots import robots_decision, robots_mode
from bintu.security.auth import api_key_scheme
from bintu.security.robots_policy import enforce_robots

logger = logging.getLogger("bintu.reader")
router = APIRouter(prefix="/api/v1/reader", tags=["Reader"])


class ReadRequest(BaseModel):
    url: str = Field(min_length=1, max_length=8192)
    max_tokens: StrictInt = Field(default=1000, ge=1, le=6000)
    include_nav: bool = False
    include_header: bool = False
    include_footer: bool = False


class ContinueRequest(BaseModel):
    cursor: str = Field(min_length=1, max_length=256)
    max_tokens: StrictInt = Field(default=1000, ge=1, le=6000)


class ReaderResponse(BaseModel):
    text: str
    start_offset: int
    end_offset: int
    has_more: bool
    next_cursor: str | None
    approx_tokens: int
    token_method: str
    boundary_split: bool
    budget_scope: str = "page_text_only"
    provenance: ReaderProvenance | None = None


def _response(result: StoredPage) -> ReaderResponse:
    fields = asdict(result.page)
    fields.pop("next_offset")
    return ReaderResponse(
        **fields,
        next_cursor=result.next_cursor,
        provenance=result.provenance,
    )


def _error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status,
        detail={"code": code, "message": message},
    )


async def _authorize(request: Request) -> str:
    principal = await authenticate_principal(request)
    await asyncio.to_thread(
        request.app.state.rate_limiter.check,
        f"user:{principal.user_id}",
    )
    request.state.bintu_principal = principal
    return principal.user_id


async def _enforce_quota(request: Request) -> None:
    principal = getattr(request.state, "bintu_principal", None)
    await enforce_entitlement(request, principal, "context_tokens")


async def _record_usage(request: Request, quantity: int) -> None:
    client = getattr(request.app.state, "supabase_client", None)
    principal = getattr(request.state, "bintu_principal", None)
    if client is None or principal is None:
        return

    queue_usage_event(
        request,
        UsageEvent.now(
            identity=principal.user_id,
            source="reader",
            feature="context_tokens",
            quantity=quantity,
        ),
    )


async def _fetch_snapshot(request: Request, payload: ReadRequest):
    set_request_target(request, payload.url)
    settings = request.app.state.settings
    target_id = hashlib.sha256(payload.url.encode("utf-8")).hexdigest()[:12]

    try:
        await enforce_robots(
            payload.url,
            settings,
            target_id,
            robots_mode_fn=robots_mode,
            robots_decision_fn=robots_decision,
        )
        document = await asyncio.to_thread(
            fetch_html_document,
            payload.url,
            settings,
        )
        return await asyncio.to_thread(
            snapshot_from_document,
            document,
            requested_url=payload.url,
            include_nav=payload.include_nav,
            include_header=payload.include_header,
            include_footer=payload.include_footer,
        )
    except HTTPException:
        raise
    except TargetURLRejected as error:
        raise _error(
            400,
            "invalid_or_unsafe_url",
            "URL must be an allowed public HTTP or HTTPS address.",
        ) from error
    except UnsupportedMediaType as error:
        raise _error(
            415,
            "unsupported_media_type",
            "Only HTML and XHTML pages are supported.",
        ) from error
    except UnsupportedContentEncoding as error:
        raise _error(
            502,
            "unsupported_content_encoding",
            "The target returned invalid or unsupported compression.",
        ) from error
    except PayloadTooLarge as error:
        raise _error(
            413,
            "payload_too_large",
            "The page exceeds the configured upstream size limit.",
        ) from error
    except ReaderDocumentTooLarge as error:
        raise _error(
            413,
            "reader_document_too_large",
            "Extracted text exceeds the reader retention limit.",
        ) from error
    except ReaderDocumentEmpty as error:
        raise _error(
            422,
            "reader_document_empty",
            "No readable text was extracted.",
        ) from error
    except UpstreamHTTPError as error:
        if error.status_code == 429:
            error_code = "upstream_rate_limited"
        elif error.status_code in (401, 402, 403):
            error_code = "upstream_access_denied"
        else:
            error_code = "upstream_http_error"

        raise _error(
            502,
            error_code,
            f"The target returned HTTP {error.status_code}.",
        ) from error
    except TooManyRedirects as error:
        raise _error(
            502,
            "too_many_redirects",
            "The target exceeded the redirect limit.",
        ) from error
    except TimeoutError as error:
        raise _error(
            504,
            "upstream_timeout",
            "The target did not respond in time.",
        ) from error
    except OSError as error:
        raise _error(
            502,
            "upstream_connection_error",
            "Could not connect to the target.",
        ) from error
    except Exception as error:
        logger.error(
            "reader_extraction_failed error_type=%s",
            type(error).__name__,
        )
        raise _error(
            500,
            "internal_error",
            "An internal extraction error occurred.",
        ) from error


@router.post(
    "/read",
    response_model=ReaderResponse,
    dependencies=[Security(api_key_scheme, scopes=[])],
)
async def read_document(request: Request, payload: ReadRequest):
    owner = await _authorize(request)
    await _enforce_quota(request)
    snapshot = await _fetch_snapshot(request, payload)
    result = request.app.state.reader_store.create(
        snapshot,
        owner=owner,
        max_tokens=payload.max_tokens,
    )
    response = _response(result)
    await _record_usage(request, response.approx_tokens)
    return response


@router.post(
    "/continue",
    response_model=ReaderResponse,
    dependencies=[Security(api_key_scheme, scopes=[])],
)
async def continue_document(request: Request, payload: ContinueRequest):
    owner = await _authorize(request)
    await _enforce_quota(request)
    try:
        result = request.app.state.reader_store.read(
            payload.cursor,
            owner=owner,
            max_tokens=payload.max_tokens,
        )
    except SnapshotUnavailable as error:
        raise _error(
            404,
            "reader_snapshot_unavailable",
            "Continuation is unavailable. Start a new read.",
        ) from error

    response = _response(result)
    await _record_usage(request, response.approx_tokens)
    return response




