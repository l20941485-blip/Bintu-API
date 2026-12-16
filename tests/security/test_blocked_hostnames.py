import pytest

from bintu.scraper.fetcher import TargetURLRejected, _parse_target


@pytest.mark.parametrize(
    "url",
    [
        "http://metadata.google.internal/",
        "http://metadata/",
        "http://instance-data/",
        "http://db.internal/",
        "http://printer.local/",
        "http://app.localhost/",
        "http://localhost./",
        "http://LOCALHOST/",
    ],
)
def test_internal_hostnames_are_rejected(url):
    with pytest.raises(TargetURLRejected):
        _parse_target(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/",
        "https://internal.example.com/",
        "https://localhost.example.org/",
        "https://notmetadata.example.com/",
    ],
)
def test_public_hostnames_are_not_blocked(url):
    _parse_target(url)
