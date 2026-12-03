from bintu.extraction.context import count_tokens, split_into_chunks


def test_table_chunk_retains_active_section_heading():
    """A table that begins a later chunk must retain its section heading."""
    heading = "# Test IDN top-level domains"
    intro = (
        "These domains were temporarily delegated for the IDN Evaluation. "
        "They illustrate internationalized domain names across scripts."
    )
    table = (
        "| Domain | Domain (A-label) | Language | Script |\n"
        "| --- | --- | --- | --- |\n"
        "| Ø§Ù„Ø¹Ø±Ø¨ÙŠØ© | xn--kgbechtv | Arabic | Arabic |\n"
        "| ÙØ§Ø±Ø³ÛŒ | xn--hgbk6aj7f53bba | Persian | Arabic |\n"
        "| ä¸­æ–‡ | xn--0zwm56d | Chinese | Han Simplified |\n"
        "| Î•Î»Î»Î·Î½Î¹ÎºÎ¬ | xn--jxalpdlp | Greek, Modern | Greek |\n"
        "| í•œêµ­ì–´ | xn--3e0bs7f | Korean | Hangul |\n"
        "| ×¢×‘×¨×™×ª | xn--4dbrk0ce | Hebrew | Hebrew |\n"
        "| æ—¥æœ¬èªž | xn--wgv71a | Japanese | Katakana |"
    )
    text = f"{heading}\n\n{intro}\n\n{table}\n"

    # Choose a budget that keeps the heading and prose together, then starts
    # a new chunk at the table.
    budget = count_tokens(f"{heading}\n\n{intro}\n\n") + 90
    chunks = split_into_chunks(text, budget)

    assert len(chunks) > 1
    table_chunk = next(
        chunk for chunk in chunks if "| Domain | Domain (A-label)" in chunk
    )
    assert heading in table_chunk
