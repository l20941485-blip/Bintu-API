from types import SimpleNamespace

from bintu.scraper.cache import DEFAULT_MAX_BYTES, TTLCache, build_html_cache, html_entry_size


def make(max_bytes: int) -> TTLCache[str]:
    return TTLCache[str](ttl_seconds=60, max_entries=100, max_bytes=max_bytes, size_of=len)


def test_evicts_oldest_when_over_byte_budget():
    c = make(10)
    for k in "abc":
        c.set(k, "xxxx")
    assert c.get("a") is None
    assert c.get("b") == "xxxx" and c.get("c") == "xxxx"


def test_get_refreshes_recency_before_eviction():
    c = make(10)
    c.set("a", "xxxx")
    c.set("b", "xxxx")
    assert c.get("a") == "xxxx"
    c.set("c", "xxxx")
    assert c.get("b") is None and c.get("a") == "xxxx"


def test_entry_larger_than_budget_is_not_cached():
    c = make(10)
    c.set("big", "x" * 11)
    assert c.get("big") is None and len(c) == 0


def test_overwrite_replaces_size_accounting():
    c = make(10)
    c.set("a", "x" * 6)
    c.set("a", "xx")
    c.set("b", "x" * 8)
    assert c.get("a") == "xx" and c.get("b") == "x" * 8


def test_clear_resets_byte_total():
    c = make(10)
    c.set("a", "x" * 9)
    c.clear()
    c.set("b", "x" * 9)
    assert c.get("b") == "x" * 9


def test_without_size_of_only_count_applies():
    c = TTLCache[str](ttl_seconds=60, max_entries=2)
    for k in "abc":
        c.set(k, "x" * 1000)
    assert c.get("a") is None and len(c) == 2


def test_html_entry_size_reads_wrapped_and_bare_documents():
    doc = SimpleNamespace(body=b"x" * 5)
    assert html_entry_size(doc) == 5
    assert html_entry_size(SimpleNamespace(document=doc)) == 5


def test_budget_always_fits_largest_allowed_page():
    big = DEFAULT_MAX_BYTES + 1
    c = build_html_cache(60, big)
    c.set("k", SimpleNamespace(body=b"x" * big))
    assert c.get("k") is not None
