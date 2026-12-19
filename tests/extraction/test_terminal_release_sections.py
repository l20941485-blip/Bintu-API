from bintu.extraction.cleaner import remove_terminal_sections


def test_removes_pypi_style_release_tail():
    text = "\n".join(
        [
            "# httpx 0.29.0",
            "Body text that matters.",
            "## Features",
            "- fast",
            "## Release files for httpx 0.29.0",
            "### Source distribution (sdist)",
            "## Security for httpx 0.29.0",
            "### Provenance",
            "## Release history Release notifications | RSS feed",
            "### 1.0.dev6",
            "Aug 31, 2026",
            "### 0.29.0 This release",
            "Nov 26, 2026",
        ]
    )
    cleaned, removed = remove_terminal_sections(text)
    assert removed == 7
    assert "## Features" in cleaned and "- fast" in cleaned
    assert "Release files" not in cleaned and "0.29.0 This release" not in cleaned


def test_version_headings_alone_are_not_a_terminal_start():
    text = "# Changelog\n## 1.2.0\nFixed things\n## 1.1.0\nOther"
    assert remove_terminal_sections(text) == (text, 0)


def test_non_terminal_heading_after_start_blocks_removal():
    text = "# T\n## Release history\n### 1.0\n## Conclusion\nReal content"
    assert remove_terminal_sections(text) == (text, 0)


def test_numbered_section_heading_is_not_a_version_follower():
    text = "# T\nIntro\n## Release files\n## 3. Installation\nBody"
    assert remove_terminal_sections(text) == (text, 0)
