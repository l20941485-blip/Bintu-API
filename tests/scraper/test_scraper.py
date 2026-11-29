"""Web fetching and HTML extraction for Bintu.

This module owns network fetching, safety checks, and article extraction without making metering or HTTP route decisions.

Important boundaries, invariants, and compatibility notes are documented here so the module stays focused on its owned behavior without drifting into unrelated routing or storage concerns.
"""

import gzip
import io
import socket
import unittest
from unittest.mock import MagicMock, patch

from bintu_api.extraction.html_extract import extract_text_result
from bintu_api.scraper.fetcher import (
    PayloadTooLarge,
    TargetURLRejected,
    TooManyRedirects,
    UnsupportedContentEncoding,
    UnsupportedMediaType,
    UpstreamHTTPError,
    _parse_target,
    _PinnedHTTPConnection,
    _read_html_response,
    fetch_html,
    fetch_html_document,
    resolve_public_addresses,
)
from bintu_api.settings import Settings


def dns_result(address: str, family: int = socket.AF_INET):
    return (family, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (address, 80))


class FakeResponse:
    def __init__(self, status=200, headers=None, body=b"<p>safe</p>"):
        self.status = status
        self.reason = "OK"
        self._headers = headers or {"Content-Type": "text/html"}
        self._body = io.BytesIO(body)

    def getheader(self, name, default=None):
        return self._headers.get(name, default)

    def read(self, size=-1):
        return self._body.read(size)


class FakeConnection:
    def __init__(self, response):
        self.response = response
        self.closed = False
        self.request_args = None

    def request(self, method, path, headers):
        self.request_args = (method, path, headers)

    def getresponse(self):
        return self.response

    def close(self):
        self.closed = True


class ScraperNetworkTests(unittest.TestCase):
    def setUp(self):
        self.settings = Settings(api_key="", rapidapi_proxy_secret="")

    def test_resolver_rejects_private_ipv4_and_ipv6(self):
        for result in (dns_result("127.0.0.1"), dns_result("::1", socket.AF_INET6)):
            with (
                self.subTest(address=result[4][0]),
                patch("bintu_api.scraper.fetcher.socket.getaddrinfo", return_value=[result]),
                self.assertRaises(TargetURLRejected),
            ):
                resolve_public_addresses("target.example", 80)

    def test_resolver_rejects_multicast_ipv4_and_ipv6(self):
        """Multicast is not a public web destination (S7)."""
        for address, family in (
            ("224.0.0.1", socket.AF_INET),
            ("239.255.255.255", socket.AF_INET),
            ("ff02::1", socket.AF_INET6),
            ("ff0e::1", socket.AF_INET6),
        ):
            with (
                self.subTest(address=address),
                patch(
                    "bintu_api.scraper.fetcher.socket.getaddrinfo",
                    return_value=[dns_result(address, family)],
                ),
                self.assertRaises(TargetURLRejected),
            ):
                resolve_public_addresses("multicast.example", 80)

    def test_resolver_rejects_multicast_mapped_ipv6(self):
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                return_value=[dns_result("::ffff:224.0.0.1", socket.AF_INET6)],
            ),
            self.assertRaises(TargetURLRejected),
        ):
            resolve_public_addresses("mapped.example", 80)

    def test_resolver_still_accepts_public_addresses(self):
        for address, family in (
            ("8.8.8.8", socket.AF_INET),
            ("2001:4860:4860::8888", socket.AF_INET6),
        ):
            with (
                self.subTest(address=address),
                patch(
                    "bintu_api.scraper.fetcher.socket.getaddrinfo",
                    return_value=[dns_result(address, family)],
                ),
            ):
                self.assertEqual(resolve_public_addresses("public.example", 80), (address,))

    def test_one_multicast_answer_poisons_the_whole_result(self):
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                return_value=[dns_result("93.184.216.34"), dns_result("224.0.0.1")],
            ),
            self.assertRaises(TargetURLRejected),
        ):
            resolve_public_addresses("mixed.example", 80)

    def test_unusual_port_is_rejected_by_default(self):
        """S8: the service is not a public host/port probe."""
        for url in (
            "http://example.com:22/",
            "http://example.com:8080/",
            "http://example.com:1/",
            "http://example.com:65535/",
        ):
            with self.subTest(url=url), self.assertRaises(TargetURLRejected):
                _parse_target(url)

    def test_default_ports_still_pass_parsing(self):
        _parsed, host, port, _ = _parse_target("http://example.com/")
        self.assertEqual((host, port), ("example.com", 80))
        _parsed, host, port, _ = _parse_target("https://example.com/")
        self.assertEqual((host, port), ("example.com", 443))
        _parsed, host, port, _ = _parse_target("http://example.com:80/explicit")
        self.assertEqual((host, port), ("example.com", 80))

    def test_configured_extra_ports_are_allowed(self):
        settings = Settings(api_key="", rapidapi_proxy_secret="", allowed_ports="80,443,8080")
        _parsed, _host, port, _ = _parse_target("http://example.com:8080/", settings=settings)
        self.assertEqual(port, 8080)

    def test_redirect_https_to_http_downgrade_is_refused(self):
        """S10: an https page must not hand us down to cleartext mid-chain."""
        first = FakeConnection(FakeResponse(status=302, headers={"Location": "http://example.com/"}))
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                return_value=[dns_result("93.184.216.34")],
            ),
            patch("bintu_api.scraper.fetcher._make_connection", return_value=first),
            self.assertRaises(TargetURLRejected),
        ):
            fetch_html("https://example.com/", self.settings)

    def test_redirect_http_to_https_upgrade_is_allowed(self):
        first = FakeConnection(FakeResponse(status=302, headers={"Location": "https://example.com/"}))
        second = FakeConnection(FakeResponse(status=200, body=b"<p>secure</p>"))
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                return_value=[dns_result("93.184.216.34")],
            ),
            patch("bintu_api.scraper.fetcher._make_connection", side_effect=[first, second]),
        ):
            self.assertEqual(fetch_html("http://example.com/", self.settings), b"<p>secure</p>")

    def test_same_scheme_redirect_still_works(self):
        first = FakeConnection(FakeResponse(status=301, headers={"Location": "/landing"}))
        second = FakeConnection(FakeResponse(status=200, body=b"<p>final</p>"))
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                return_value=[dns_result("93.184.216.34")],
            ),
            patch("bintu_api.scraper.fetcher._make_connection", side_effect=[first, second]),
        ):
            self.assertEqual(fetch_html("https://example.com/", self.settings), b"<p>final</p>")

    def test_private_dns_answer_is_rejected_before_connecting(self):
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                return_value=[dns_result("10.0.0.7")],
            ),
            patch("bintu_api.scraper.fetcher._make_connection") as make_connection,
            self.assertRaises(TargetURLRejected),
        ):
            fetch_html("http://target.example/", self.settings)

        make_connection.assert_not_called()

    def test_public_to_private_redirect_is_rejected_before_second_connect(self):
        redirect_response = FakeResponse(
            status=302,
            headers={"Location": "http://internal.example/admin"},
            body=b"",
        )
        connection = FakeConnection(redirect_response)
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                side_effect=[
                    [dns_result("93.184.216.34")],
                    [dns_result("192.168.1.20")],
                ],
            ),
            patch("bintu_api.scraper.fetcher._make_connection", return_value=connection) as make_connection,
            self.assertRaises(TargetURLRejected),
        ):
            fetch_html("http://public.example/", self.settings)

        make_connection.assert_called_once()
        self.assertTrue(connection.closed)

    def test_dns_changes_are_rechecked_for_each_redirect(self):
        first = FakeConnection(FakeResponse(status=302, headers={"Location": "http://second.example/page"}, body=b""))
        second = FakeConnection(FakeResponse(body=b"<p>done</p>"))
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                side_effect=[
                    [dns_result("93.184.216.34")],
                    [dns_result("1.1.1.1")],
                ],
            ) as resolve,
            patch("bintu_api.scraper.fetcher._make_connection", side_effect=[first, second]) as make_connection,
        ):
            body = fetch_html("http://first.example/", self.settings)

        self.assertEqual(body, b"<p>done</p>")
        self.assertEqual(resolve.call_count, 2)
        self.assertEqual(make_connection.call_args_list[0].args[2], "93.184.216.34")
        self.assertEqual(make_connection.call_args_list[1].args[2], "1.1.1.1")

    def test_socket_connects_to_validated_address_not_hostname(self):
        connection = _PinnedHTTPConnection("target.example", "93.184.216.34", 80, 3.0)
        fake_socket = MagicMock()
        with patch("bintu_api.scraper.fetcher.socket.create_connection", return_value=fake_socket) as connect:
            connection.connect()

        connect.assert_called_once_with(("93.184.216.34", 80), 3.0, None)
        connection.close()

    def test_html_reader_is_chunk_bounded_and_stops_over_limit(self):
        response = FakeResponse(body=b"x" * 4097)
        with self.assertRaises(PayloadTooLarge):
            _read_html_response(response, 4096)

        self.assertEqual(response._body.tell(), 4097)

    def test_html_reader_rejects_non_html_before_read(self):
        response = FakeResponse(headers={"Content-Type": "application/pdf"}, body=b"%PDF")
        with self.assertRaises(UnsupportedMediaType):
            _read_html_response(response, 4096)

        self.assertEqual(response._body.tell(), 0)

    def test_html_reader_decodes_gzip_with_decoded_size_limit(self):
        body = gzip.compress(b"<p>compressed HTML</p>")
        response = FakeResponse(
            headers={"Content-Type": "text/html", "Content-Encoding": "gzip"},
            body=body,
        )

        self.assertEqual(_read_html_response(response, 4096), b"<p>compressed HTML</p>")

    def test_html_reader_rejects_gzip_expansion_over_limit(self):
        body = gzip.compress(b"x" * 4097)
        response = FakeResponse(
            headers={"Content-Type": "text/html", "Content-Encoding": "gzip"},
            body=body,
        )

        with self.assertRaises(PayloadTooLarge):
            _read_html_response(response, 4096)

    def test_html_reader_rejects_unsupported_content_encoding(self):
        response = FakeResponse(
            headers={"Content-Type": "text/html", "Content-Encoding": "br"},
            body=b"compressed",
        )

        with self.assertRaises(UnsupportedContentEncoding):
            _read_html_response(response, 4096)

    def test_redirect_limit_is_enforced(self):
        self.settings = Settings(api_key="", rapidapi_proxy_secret="")
        self.settings = self.settings.__class__(api_key="", rapidapi_proxy_secret="", max_redirects=1)
        redirect = FakeConnection(FakeResponse(status=302, headers={"Location": "/again"}, body=b""))
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                return_value=[dns_result("93.184.216.34")],
            ),
            patch("bintu_api.scraper.fetcher._make_connection", return_value=redirect),
            self.assertRaises(TooManyRedirects),
        ):
            fetch_html("http://target.example/", self.settings)

    def test_plain_200_without_location_header_returns_body(self):
        """Regression: a 200 with no Location header must not be treated as a redirect."""
        connection = FakeConnection(
            FakeResponse(status=200, headers={"Content-Type": "text/html"}, body=b"<p>hello</p>")
        )
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                return_value=[dns_result("93.184.216.34")],
            ),
            patch("bintu_api.scraper.fetcher._make_connection", return_value=connection),
        ):
            body = fetch_html("http://target.example/", self.settings)

        self.assertEqual(body, b"<p>hello</p>")
        self.assertEqual(connection.request_args[2]["Accept-Encoding"], "identity")
        self.assertTrue(connection.closed)

    def test_fetch_html_document_keeps_response_charset(self):
        response = FakeResponse(
            headers={"Content-Type": "text/html; charset=iso-8859-1"},
            body=b"<p>caf\xe9</p>",
        )
        connection = FakeConnection(response)
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                return_value=[dns_result("93.184.216.34")],
            ),
            patch("bintu_api.scraper.fetcher._make_connection", return_value=connection),
        ):
            document = fetch_html_document("http://target.example/", self.settings)

        self.assertEqual(document.body, b"<p>caf\xe9</p>")
        self.assertEqual(document.charset, "iso-8859-1")

    def test_redirect_makes_exactly_two_requests_and_returns_final_body(self):
        """Regression: one Location header must trigger exactly one re-fetch."""
        first = FakeConnection(FakeResponse(status=302, headers={"Location": "/final"}, body=b""))
        second = FakeConnection(FakeResponse(status=200, body=b"<p>final</p>"))
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                return_value=[dns_result("93.184.216.34")],
            ),
            patch("bintu_api.scraper.fetcher._make_connection", side_effect=[first, second]),
        ):
            body = fetch_html("http://target.example/start", self.settings)

        self.assertEqual(body, b"<p>final</p>")
        self.assertEqual(second.request_args[1], "/final")
        self.assertTrue(first.closed)
        self.assertTrue(second.closed)

    def test_upstream_error_status_raises_upstream_http_error(self):
        connection = FakeConnection(FakeResponse(status=404, headers={"Content-Type": "text/html"}, body=b""))
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                return_value=[dns_result("93.184.216.34")],
            ),
            patch("bintu_api.scraper.fetcher._make_connection", return_value=connection),
        ):
            with self.assertRaises(UpstreamHTTPError) as raised:
                fetch_html("http://target.example/missing", self.settings)

        self.assertEqual(raised.exception.status_code, 404)

    def test_non_ascii_and_space_in_request_target_are_percent_encoded(self):
        """http.client writes the request line as latin-1, so the target must be ASCII."""
        connection = FakeConnection(FakeResponse(body=b"<p>ok</p>"))
        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                return_value=[dns_result("93.184.216.34")],
            ),
            patch("bintu_api.scraper.fetcher._make_connection", return_value=connection),
        ):
            fetch_html("http://target.example/café?q=a b", self.settings)

        self.assertEqual(connection.request_args[1], "/caf%C3%A9?q=a%20b")

    def test_fetch_tries_next_address_after_connection_failure(self):
        first = MagicMock()
        first.request.side_effect = OSError("first address unavailable")

        second = FakeResponse()
        second_connection = FakeConnection(second)

        with (
            patch(
                "bintu_api.scraper.fetcher.socket.getaddrinfo",
                return_value=[
                    dns_result("93.184.216.34"),
                    dns_result("8.8.8.8"),
                ],
            ),
            patch(
                "bintu_api.scraper.fetcher._make_connection",
                side_effect=[first, second_connection],
            ) as make_connection,
        ):
            document = fetch_html_document(
                "http://example.com/",
                self.settings,
            )

        self.assertEqual(document.body, b"<p>safe</p>")
        self.assertEqual(document.final_url, "http://example.com/")
        self.assertEqual(make_connection.call_count, 2)
        first.close.assert_called_once()
        self.assertTrue(second_connection.request_args)
        self.assertTrue(second_connection.closed)


def test_adjacent_links_do_not_run_together():
    html = b"<p><a href='/a'>culture</a><a href='/b'>salt</a></p>"
    result = extract_text_result(
        html,
        max_characters=1000,
        base_url="https://example.com/",
    )
    assert "culture (https://example.com/a) salt (https://example.com/b)" in result.text
    assert "culturesalt" not in result.text
    assert ")salt" not in result.text


def test_adjacent_inline_nodes_do_not_run_together():
    html = (
        b"<p>Main ingredients: "
        b"<a href='/flour'>Flour</a>"
        b"<a href='/water'>water</a>"
        b"<span>sourdough culture</span>"
        b"<a href='/salt'>salt</a>"
        b"</p>"
    )
    result = extract_text_result(
        html,
        max_characters=1000,
        base_url="https://example.com/",
    )

    assert "Flourwater" not in result.text
    assert "culturesalt" not in result.text
    assert "sourdough culture salt" in result.text


def test_wikipedia_edit_links_are_removed():
    html = (
        b"<h2 id='History'>History"
        b"<span class='mw-editsection'>"
        b"<a href='/w/index.php?title=Sourdough&amp;action=edit&amp;section=1'>edit</a>"
        b"</span>"
        b"</h2>"
        b"<p>Sourdough history text.</p>"
    )
    result = extract_text_result(
        html,
        max_characters=1000,
        base_url="https://en.wikipedia.org/wiki/Sourdough",
    )

    assert "edit" not in result.text
    assert "Sourdough history text." in result.text


def test_wikipedia_infobox_ingredient_links_do_not_run_together():
    html = (
        b"<table><tr><th>Main ingredients</th>"
        b"<td>"
        b"<a href='/wiki/Flour'>Flour</a>"
        b"<a href='/wiki/Water'>water</a>"
        b"<span>sourdough culture</span>"
        b"<a href='/wiki/Salt'>salt</a>"
        b"</td></tr></table>"
    )
    result = extract_text_result(
        html,
        max_characters=2000,
        base_url="https://en.wikipedia.org/wiki/Sourdough",
    )

    assert "sourdough culture salt" in result.text
    assert "sourdough culturesalt" not in result.text


def test_links_false_removes_urls():
    html = b"<p>Read <a href='https://example.com/page'>the guide</a>.</p>"
    result = extract_text_result(
        html,
        max_characters=1000,
        base_url="https://example.com/",
        links="false",
    )
    assert "the guide" in result.text
    assert "https://example.com/page" not in result.text


def test_links_footnotes_collects_references():
    html = b"<p>Read <a href='https://example.com/page'>the guide</a>.</p>"
    result = extract_text_result(
        html,
        max_characters=1000,
        base_url="https://example.com/",
        links="footnotes",
    )
    assert "the guide [1]" in result.text
    assert "## Links" in result.text
    assert "1. [example.com/page](<https://example.com/page>)" in result.text


def test_invalid_links_mode_is_rejected():
    import pytest

    with pytest.raises(ValueError):
        extract_text_result(
            b"<p>text</p>",
            max_characters=100,
            base_url="https://example.com/",
            links="bogus",
        )


def test_headings_are_converted_to_markdown():
    html = b"<article><h2>Section title</h2><p>Body text.</p></article>"
    result = extract_text_result(
        html,
        max_characters=1000,
        base_url="https://example.com/",
    )
    assert "## Section title" in result.text


if __name__ == "__main__":
    unittest.main(verbosity=2)







def test_transient_429_retries_then_succeeds() -> None:
    from unittest.mock import patch

    from bintu_api.scraper.fetcher import fetch_html_document
    from bintu_api.settings import Settings

    settings = Settings(api_key="test-key", rapidapi_proxy_secret="test-secret")
    responses = [
        FakeConnection(FakeResponse(status=429, headers={"Content-Type": "text/html", "Retry-After": "0.05"}, body=b"")),
        FakeConnection(FakeResponse(status=200, headers={"Content-Type": "text/html"}, body=b"<p>ok</p>")),
    ]
    with (
        patch("bintu_api.scraper.fetcher.socket.getaddrinfo", return_value=[dns_result("93.184.216.34")]),
        patch("bintu_api.scraper.fetcher._make_connection", side_effect=responses),
        patch("bintu_api.scraper.fetcher.time.sleep"),
    ):
        fetched = fetch_html_document("http://target.example/article", settings)

    assert fetched.status == 200
    assert fetched.body == b"<p>ok</p>"
