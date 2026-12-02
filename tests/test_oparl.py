"""Source quirks of ALLRIS OParl responses."""

import httpx
import pytest

from kiezrausch.pipelines import oparl as oparl_module
from kiezrausch.pipelines.oparl import OParlClient

LIST_URL = "https://oparl.example/papers"


def client(handler) -> OParlClient:
    oparl = OParlClient(user_agent="test", allowed_hosts={"oparl.example"}, retries=0)
    oparl._http = httpx.Client(transport=httpx.MockTransport(handler))
    return oparl


def test_raw_control_characters_inside_strings_are_accepted():
    body = b'{"data": [{"name": "Zeile 1\nZeile 2\t"}]}'  # raw newline and tab
    oparl = client(lambda request: httpx.Response(200, content=body))

    assert oparl.get_json(LIST_URL)["data"][0]["name"] == "Zeile 1\nZeile 2\t"


def test_last_page_is_found_and_server_errors_are_not_taken_for_the_end():
    def serve(last_page, failing_page=None):
        def handler(request):
            number = int(request.url.params["p"])
            if number == failing_page:
                return httpx.Response(500)
            return httpx.Response(
                200, json={"data": [{}] if number <= last_page else []}
            )

        return handler

    assert client(serve(last_page=5))._last_page_number(LIST_URL) == 5
    with pytest.raises(httpx.HTTPStatusError):
        client(serve(last_page=5, failing_page=4))._last_page_number(LIST_URL)


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example/file.pdf",
        "http://oparl.example/file.pdf",  # downgrade
        "https://oparl.example.evil.example/file.pdf",  # look-alike host
        "https://127.0.0.1:8001/",
        "https://169.254.169.254/latest/meta-data/",
    ],
)
def test_urls_outside_the_bvv_host_or_https_are_refused_before_any_request(url):
    requests = []
    oparl = client(lambda request: requests.append(request) or httpx.Response(200))

    with pytest.raises(ValueError, match="Refusing"):
        oparl.download(url)
    assert requests == []


def test_redirects_are_checked_hop_by_hop():
    seen = []

    def handler(request):
        seen.append(str(request.url))
        if request.url.path == "/ok":
            return httpx.Response(200, content=b"%PDF")
        target = {
            "/same": "/ok",
            "/away": "https://169.254.169.254/latest/meta-data/",
        }[request.url.path]
        return httpx.Response(302, headers={"Location": target})

    oparl = client(handler)

    assert oparl.download("https://oparl.example/same")[0] == b"%PDF"
    with pytest.raises(ValueError, match="Refusing"):
        oparl.download("https://oparl.example/away")
    assert not any("169.254" in url for url in seen)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"x" * 11),  # declared in Content-Length
        httpx.Response(200, content=iter([b"x" * 6, b"x" * 6])),  # chunked
    ],
    ids=["declared", "streamed"],
)
def test_responses_over_the_size_cap_are_rejected(monkeypatch, response):
    monkeypatch.setattr(oparl_module, "MAX_DOWNLOAD_BYTES", 10)
    oparl = client(lambda request: response)

    with pytest.raises(ValueError, match="exceeds"):
        oparl.download("https://oparl.example/file.pdf")
