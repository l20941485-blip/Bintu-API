from bintu_api.errors.codes import ERROR_CODES
from bintu_api.errors.tool_errors import ToolError, retry_policy_for_code


def test_caller_rate_limited_is_registered() -> None:
    assert "caller_rate_limited" in ERROR_CODES


def test_caller_rate_limited_is_retryable_after_delay() -> None:
    retryable, retry_with = retry_policy_for_code("caller_rate_limited")
    assert retryable is True
    assert retry_with == "retry_after_delay"


def test_caller_and_upstream_rate_limits_are_distinct() -> None:
    caller = ToolError(
        "caller_rate_limited",
        "Bintu request rate limit was exceeded.",
        "Wait for the Retry-After interval before retrying.",
    )
    upstream = ToolError(
        "upstream_rate_limited",
        "The target is rate limiting requests.",
        "Retry after a short delay or use another public URL.",
    )

    assert caller.code == "caller_rate_limited"
    assert upstream.code == "upstream_rate_limited"
    assert caller.code != upstream.code
