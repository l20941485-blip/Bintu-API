"""Summaries must follow the request (sections, mode, count), not the cache row."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from bintu.extraction.cache_policy import DEFAULT_MAX_TEXT_CHARACTERS
from bintu.extraction.cache_store import CachedMarkdown
from bintu.extraction.request_context import ScrapeRequestContext
from bintu.extraction.scrape_options import ScrapeOptions
from bintu.extraction.scrape_service import ScrapeService, build_extractive_summary_payload
from bintu.extraction.summarizer import build_extractive_summary

MARKDOWN = (
    "# Guide\n\n"
    "Bintu extracts clean Markdown for retrieval.\n\n"
    "## Features\n\n"
    "Section filtering keeps only the requested headings in the summary.\n\n"
    "## Security\n\n"
    "Requests never execute scripts from the source page.\n"
)


class FakeCache:
    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value):
        self.data[key] = value


def fake_document():
    return SimpleNamespace(
        body=b"<html><body><p>Document body.</p></body></html>",
        charset="utf-8",
        final_url="https://example.com/final",
    )


def make_request(cache):
    settings = SimpleNamespace(max_text_characters=DEFAULT_MAX_TEXT_CHARACTERS)
    app_state = SimpleNamespace(settings=settings, supabase_client=object(), cache=cache)
    return SimpleNamespace(
        app=SimpleNamespace(state=app_state),
        state=SimpleNamespace(request_id="request-id"),
    )


def make_service(cache):
    return ScrapeService(
        cache=cache,
        persistent_cache_reader=AsyncMock(return_value=None),
        persistent_cache_writer=AsyncMock(),
        robots_enforcer=AsyncMock(),
        html_fetcher=MagicMock(return_value=fake_document()),
        rendered_html_fetcher=AsyncMock(return_value=fake_document()),
        text_extractor=MagicMock(return_value=SimpleNamespace(text="extracted", truncated=False)),
        source_decoder=MagicMock(return_value="source"),
        cache_event_logger=MagicMock(),
    )


async def call_service(service, request, **overrides):
    arguments = {
        "include_nav": False,
        "include_header": False,
        "include_footer": False,
        "render_js": False,
    }
    arguments.update(overrides)
    context = ScrapeRequestContext(
        settings=request.app.state.settings,
        database_client=request.app.state.supabase_client,
        request_id=request.state.request_id,
    )
    options = ScrapeOptions(**arguments)
    return await service.fetch_and_extract(context, "https://example.com/page", options)


def stored_summary():
    options = SimpleNamespace(sections=None, summary_mode="key_sentences", summary_sentence_count=4)
    return build_extractive_summary_payload(MARKDOWN, options)


async def call_with_cached_row(content_cleaning, **overrides):
    row = CachedMarkdown(markdown=MARKDOWN, truncated=False, content_cleaning=content_cleaning)
    cache = FakeCache()
    request = make_request(cache)
    service = make_service(cache)
    with (
        patch("bintu.extraction.scrape_service.is_persistent_cache_enabled", return_value=True),
        patch("bintu.extraction.scrape_service.read_persistent_cache", AsyncMock(return_value=row)),
    ):
        _, result, layer, _ = await call_service(service, request, **overrides)
    assert layer == "persistent"
    return result


def test_heading_scope_limits_candidates():
    summary = build_extractive_summary(
        MARKDOWN, mode="leading", sentence_count=5, heading_scope=("Features",)
    )
    assert summary.returned_sentence_count == 1
    assert summary.sentences[0].heading_path == ("Guide", "Features")


def test_heading_scope_ignores_edit_suffix_and_case():
    markdown = "# Guide\n\n## Features[edit]\n\nSection filtering keeps only the requested headings.\n"
    summary = build_extractive_summary(
        markdown, mode="leading", sentence_count=3, heading_scope=("features",)
    )
    assert summary.returned_sentence_count == 1


@pytest.mark.asyncio
async def test_sections_scope_the_summary_on_extraction_path():
    cache = FakeCache()
    request = make_request(cache)
    service = make_service(cache)
    with patch(
        "bintu.extraction.scrape_service.extract_main_content",
        return_value=(MARKDOWN, True),
    ):
        _, result, _, _ = await call_service(
            service,
            request,
            main_content_only=True,
            sections=["Features"],
            summary_mode="leading",
            summary_sentence_count=5,
        )
    paths = [tuple(item["heading_path"]) for item in result.content_cleaning["extractive_summary"]["sentences"]]
    assert paths
    assert all("Features" in path for path in paths)


@pytest.mark.asyncio
async def test_cached_row_without_summary_still_gets_requested_summary():
    result = await call_with_cached_row(
        {"applied": True, "strategy": "main_content"},
        summary_mode="leading",
        summary_sentence_count=2,
    )
    summary = result.content_cleaning["extractive_summary"]
    assert summary["mode"] == "leading"
    assert summary["returned_sentence_count"] == 2


@pytest.mark.asyncio
async def test_cached_summary_is_rebuilt_for_a_different_mode_and_count():
    result = await call_with_cached_row(
        {"applied": True, "extractive_summary": stored_summary()},
        summary_mode="leading",
        summary_sentence_count=1,
    )
    summary = result.content_cleaning["extractive_summary"]
    assert summary["mode"] == "leading"
    assert summary["requested_sentence_count"] == 1


@pytest.mark.asyncio
async def test_cached_summary_is_not_replayed_when_none_requested():
    result = await call_with_cached_row({"applied": True, "extractive_summary": stored_summary()})
    assert "extractive_summary" not in result.content_cleaning


@pytest.mark.asyncio
async def test_cached_summary_follows_requested_sections():
    result = await call_with_cached_row(
        {"applied": True, "extractive_summary": stored_summary()},
        sections=["Features"],
        summary_mode="leading",
        summary_sentence_count=5,
    )
    paths = [tuple(item["heading_path"]) for item in result.content_cleaning["extractive_summary"]["sentences"]]
    assert paths
    assert all("Features" in path for path in paths)
