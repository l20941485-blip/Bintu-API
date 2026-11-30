"""MCP-compatible tool discovery and invocation helpers.


Two surfaces intentionally share the same tool definitions:


- /mcp/tools and /mcp/tools/call are legacy JSON helper endpoints.
- /mcp is the standard stateless Streamable HTTP endpoint implemented in
  bintu_api.mcp.streamable.


Successful tool calls expose the extraction envelope as structuredContent
and preserve its JSON representation in content[0].text.
"""

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Security
from pydantic import ValidationError

from bintu_api.api import mcp_adapter
from bintu_api.errors.tool_errors import ToolError, build_mcp_tool_error_result, retry_policy_for_code
from bintu_api.mcp.assistant import (
    ASSISTANT_TOOL_NAME,
    CHAT_TOOL_NAME,
    assistant_tool_definition,
    call_chat_tool,
    chat_tool_definition,
    call_assistant_tool,
)
from bintu_api.mcp.protocol import _tool_error_for_extraction_exception
from bintu_api.mcp.schemas import (
    TOOL_ANNOTATIONS,
    TOOL_DESCRIPTION,
    TOOL_INPUT_SCHEMA,
    TOOL_NAME,
    TOOL_OUTPUT_SCHEMA,
    TOOL_TITLE,
)
from bintu_api.mcp.tools import ToolArguments, ToolCallRequest
from bintu_api.observability import log_extraction_completed
from bintu_api.security.auth import (
    api_key_scheme,
    mcp_rate_limit_identity,
    verify_mcp_api_access,
)
from bintu_api.settings import Settings

router = APIRouter(prefix="/mcp", tags=["MCP"])


logger = logging.getLogger("bintu_api.mcp")


def _mcp_error_response(
    code: str,
    message: str,
    hint: str,
) -> dict[str, Any]:
    """Return a stable in-band tool error."""
    retryable, retry_with = retry_policy_for_code(code)
    error = ToolError(
        code=code,
        message=message,
        hint=hint.strip() or None,
        retryable=retryable,
        retry_with=retry_with,
    )
    logger.info("mcp_tool_error code=%s", error.code)
    return build_mcp_tool_error_result(error)


@router.get("/tools")
async def list_tools(request: Request) -> dict[str, Any]:
    return {
        "tools": [
            {
                "name": TOOL_NAME,
                "title": TOOL_TITLE,
                "description": TOOL_DESCRIPTION,
                "inputSchema": TOOL_INPUT_SCHEMA,
                "outputSchema": TOOL_OUTPUT_SCHEMA,
                "annotations": TOOL_ANNOTATIONS,
            },
            assistant_tool_definition(),
            chat_tool_definition(),
        ]
    }


@router.post(
    "/tools/call",
    dependencies=[Security(api_key_scheme, scopes=[])],
)
async def call_tool(
    payload: ToolCallRequest,
    request: Request,
) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    verify_mcp_api_access(request, settings)

    if payload.name not in (TOOL_NAME, ASSISTANT_TOOL_NAME, CHAT_TOOL_NAME):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "unknown_tool",
                "message": f"Unknown MCP tool: {payload.name}.",
                "hint": f"Use a supported tool: {TOOL_NAME}, {ASSISTANT_TOOL_NAME}, or {CHAT_TOOL_NAME}.",
            },
        )

    if payload.name == CHAT_TOOL_NAME:
        return await call_chat_tool(request, settings, payload.request_id, payload.params)

    if payload.name == ASSISTANT_TOOL_NAME:
        return await call_assistant_tool(
            request=request,
            settings=settings,
            request_id=None,
            params={"name": payload.name, "arguments": payload.arguments},
        )

    try:
        arguments = ToolArguments.model_validate(payload.arguments)
    except ValidationError as error:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_tool_arguments",
                "message": "The tool arguments are invalid.",
                "hint": "Check the tool input schema and retry.",
                "errors": error.errors(),
            },
        ) from error

    if arguments.render_js and not settings.render_js_enabled:
        return _mcp_error_response(
            "render_js_disabled",
            "JavaScript rendering is disabled on this service.",
            "Retry with render_js=false for plain HTML extraction.",
        )

    await asyncio.to_thread(
        request.app.state.rate_limiter.check,
        mcp_rate_limit_identity(request, settings),
    )

    sections = arguments.sections

    try:
        document, cached, cache_layer, _revalidated = await mcp_adapter.fetch_and_extract(
            request,
            arguments.url,
            include_nav=False,
            include_header=False,
            include_footer=False,
            render_js=arguments.render_js,
            skip_cache=not arguments.cache,
            persist=arguments.persist,
            mode=arguments.mode,
            max_tokens=arguments.max_tokens,
            links=arguments.links,
            footnote_url_policy=arguments.footnote_url_policy,
            max_footnote_url_length=arguments.max_footnote_url_length,
            sections=sections,
            main_content_only=arguments.main_content_only,
            exclude_terminal_sections=arguments.exclude_terminal_sections,
            summary_mode=arguments.summary_mode,
            summary_sentence_count=arguments.summary_sentence_count,
        )

    except mcp_adapter.TargetURLRejected as error:
        return _mcp_error_response(
            "invalid_or_unsafe_url",
            "The target URL is invalid or unsafe.",
            "Use an absolute public HTTP or HTTPS URL.",
        )
    except (
        mcp_adapter.UnsupportedMediaType,
        mcp_adapter.UnsupportedContentEncoding,
        mcp_adapter.PayloadTooLarge,
        mcp_adapter.UpstreamHTTPError,
        mcp_adapter.TooManyRedirects,
        mcp_adapter.UpstreamRenderError,
        TimeoutError,
        OSError,
    ) as error:
        tool_error = _tool_error_for_extraction_exception(error)
        logger.info("mcp_tool_error error_type=%s code=%s", type(error).__name__, tool_error.code)
        return build_mcp_tool_error_result(tool_error)
    except HTTPException as error:
        detail = error.detail
        if isinstance(detail, dict) and isinstance(
            detail.get("code"),
            str,
        ):
            return _mcp_error_response(
                detail["code"],
                str(detail.get("message", "Extraction failed.")),
                str(detail.get("hint", "")).strip(),
            )
        raise

    except Exception as error:
        # Catch-all for any unexpected errors: return stable MCP error
        # rather than a malformed payload or 500 status code.
        logger.exception("unexpected_error MCP tool call")
        return _mcp_error_response(
            "internal_error",
            "An unexpected error occurred during tool execution.",
            str(error),
        )

    cache_economics = mcp_adapter.build_cache_economics(document, cached, cache_layer)

    context = await mcp_adapter.run_extraction(
        request,
        arguments.url,
        mode=arguments.mode,
        max_tokens=arguments.max_tokens,
        chunk_strategy=arguments.chunk_strategy,
        overlap_tokens=arguments.overlap_tokens,
        return_metadata=arguments.return_metadata,
        compact_chunks=arguments.compact_chunks,
        include_heading_path=arguments.include_heading_path,
        include_page_context=arguments.include_page_context,
        sections=sections,
        cache=arguments.cache,
        render_js=arguments.render_js,
        links=arguments.links,
        include_nav=False,
        include_header=False,
        include_footer=False,
        identity=mcp_rate_limit_identity(request, settings),
        raw_text=cached.markdown,
        content_truncated=cached.truncated,
        html_source_text=(mcp_adapter.decode_source_text(document) if document is not None else ""),
        cache_hit=cache_layer != "none",
        cache_layer=cache_layer,
        document=document,
        settings=settings,
        cache_economics=cache_economics,
        extracted_at=cached.extracted_at,
        content_cleaning=getattr(cached, "content_cleaning", None) or {"applied": False, "strategy": "standard"},
    )

    log_extraction_completed(
        request_id=getattr(
            getattr(request, "state", None),
            "request_id",
            None,
        ),
        url=arguments.url,
        mode=context.mode,
        cache_hit=context.cache_hit,
        cache_layer=context.cache_layer,
        approx_tokens=context.approx_tokens,
        html_tokens=context.html_tokens,
        tokens_saved_estimate=context.tokens_saved_estimate,
        truncated=context.truncated,
        limiting_factor=context.limiting_factor,
    )

    envelope = mcp_adapter.build_mcp_envelope(context, arguments.url)

    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(envelope, ensure_ascii=False),
            }
        ],
        "structuredContent": envelope,
        "isError": False,
    }
