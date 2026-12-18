from types import SimpleNamespace

from bintu.metering.extraction import queue_extraction_usage


def _request():
    return SimpleNamespace(state=SimpleNamespace())


def test_queues_event_from_usage_dict():
    request = _request()
    queued = queue_extraction_usage(
        request,
        {"billable_units": 120, "unit": "context_tokens"},
        identity="u1",
        organization_id="o1",
        source="mobile",
    )
    event = request.state.bintu_usage_event
    assert queued is True
    assert (event.identity, event.organization_id, event.source) == ("u1", "o1", "mobile")
    assert (event.feature, event.quantity) == ("context_tokens", 120)


def test_zero_units_is_recorded_for_audit():
    request = _request()
    assert queue_extraction_usage(
        request,
        {"billable_units": 0, "unit": "chunk_tokens"},
        identity="u1",
        organization_id=None,
        source="rest",
    )
    assert request.state.bintu_usage_event.quantity == 0


def test_invalid_usage_queues_nothing():
    for usage in (None, {}, {"unit": "context_tokens"}, {"billable_units": -1, "unit": "x"}, {"billable_units": True, "unit": "x"}):
        request = _request()
        assert queue_extraction_usage(
            request, usage, identity="u1", organization_id=None, source="rest"
        ) is False
        assert not hasattr(request.state, "bintu_usage_event")


def test_cache_credit_records_separate_cached_feature():
    request = _request()
    assert queue_extraction_usage(
        request,
        {"billable_units": 80, "unit": "context_tokens", "cache_credit_applied": True},
        identity="u1",
        organization_id=None,
        source="rest",
    )
    event = request.state.bintu_usage_event
    assert (event.feature, event.quantity) == ("context_tokens_cached", 80)


def test_cache_flag_must_be_a_true_boolean():
    for flag in (False, None, "true", 1):
        request = _request()
        queue_extraction_usage(
            request,
            {"billable_units": 80, "unit": "chunk_tokens", "cache_credit_applied": flag},
            identity="u1",
            organization_id=None,
            source="rest",
        )
        assert request.state.bintu_usage_event.feature == "chunk_tokens"
