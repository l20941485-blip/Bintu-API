import idna
import pytest

from bintu.scraper.host_norm import normalize_idn_host


@pytest.mark.parametrize(
    "host",
    [
        "\U0001f600.example",
        "\u270adf.ws",
        "xn--8o8h.example",
        "XN--8O8H.EXAMPLE",
    ],
)
def test_symbol_hosts_normalize_and_are_idempotent(host):
    once = normalize_idn_host(host)

    assert once.isascii()
    assert normalize_idn_host(once) == once


@pytest.mark.parametrize(
    "host",
    [
        "xn--a.example",
        "xn--.example",
        "xn--a-.example",
        "exa mple.com",
        "\U0001f600\u202e.example",
    ],
)
def test_unsafe_labels_rejected(host):
    with pytest.raises(idna.IDNAError):
        normalize_idn_host(host)
