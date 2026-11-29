import idna
import pytest

from bintu_api.scraper.fetcher import _parse_target
from bintu_api.scraper.host_norm import normalize_idn_host
from bintu_api.settings import Settings

SETTINGS = Settings(api_key="", rapidapi_proxy_secret="")


@pytest.mark.parametrize("host", ["🐴.example", "xn--8o8h.example", "XN--8O8H.EXAMPLE", "✪df.ws"])
def test_symbol_hosts_normalize_and_are_idempotent(host):
    once = normalize_idn_host(host)
    assert once.isascii()
    assert normalize_idn_host(once) == once


@pytest.mark.parametrize("host", ["xn--a.example", "xn--.example", "xn--a-.example", "exa mple.com", "🐴\u202e.example"])
def test_unsafe_labels_rejected(host):
    with pytest.raises(idna.IDNAError):
        normalize_idn_host(host)


def test_preencoded_emoji_url_parses():
    _, host, _, _ = _parse_target("https://xn--8o8h.example/", SETTINGS)
    assert host == "xn--8o8h.example"
