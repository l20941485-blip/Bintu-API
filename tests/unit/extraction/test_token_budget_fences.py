from bintu.extraction.cleaner import drop_empty_fences
from bintu.extraction.fences import fence_blocks
from bintu.extraction.token_budget import truncate_to_token_budget

F = "\x60" * 3


def test_cut_tilde_block_gets_tilde_closer() -> None:
    text = "~~~\n" + "line one of code\n" * 20 + "~~~"

    result, truncated = truncate_to_token_budget(text, 10)

    assert truncated is True
    assert result.split("\n")[-1] == "~~~"
    assert fence_blocks(result.split("\n")) == [(0, 2)]


def test_cut_four_backtick_block_gets_four_backtick_closer() -> None:
    fence = "\x60" * 4
    text = f"{fence}\n" + "code line number one\n" * 10 + fence

    result, _ = truncate_to_token_budget(text, 12)

    assert result.split("\n")[-1] == fence
    assert fence_blocks(result.split("\n")) == [(0, 2)]


def test_unclosed_opener_is_not_given_a_closer() -> None:
    text = f"{F}python\n" + "word " * 100

    result, truncated = truncate_to_token_budget(text, 20)

    assert truncated is True
    assert result.split("\n")[-1] != F
    assert fence_blocks(result.split("\n")) == []


def test_closed_block_before_the_cut_is_left_alone() -> None:
    text = f"{F}\nx = 1\n{F}\n" + "word " * 100

    result, _ = truncate_to_token_budget(text, 20)

    assert result.split("\n").count(F) == 2
    assert fence_blocks(result.split("\n")) == [(0, 2)]


def test_drop_empty_fences_handles_tilde_and_info_strings() -> None:
    assert drop_empty_fences("a\n~~~\n~~~\nb") == "a\nb"
    assert drop_empty_fences(f"a\n{F}python\n{F}\nb") == "a\nb"
    assert drop_empty_fences(f"{F}\nx\n{F}") == f"{F}\nx\n{F}"
