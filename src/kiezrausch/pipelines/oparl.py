"""Minimal read-only OParl 1.x client: objects, paginated lists and file downloads.

OParl responses are third-party data: every URL in them is untrusted. The client
only talks https to the hosts it was built for, checks every redirect hop, and
caps response sizes.
"""

from __future__ import annotations

import json
import time
from collections.abc import Collection, Iterator
from typing import Any
from urllib.parse import urlsplit

import httpx
from django.conf import settings

from kiezrausch.bvvs.models import BVV

RETRY_STATUS_CODES = {429, 500, 502, 503, 504}
MAX_REDIRECTS = 5
MAX_JSON_BYTES = 50 * 1024 * 1024
MAX_DOWNLOAD_BYTES = 150 * 1024 * 1024  # largest stored PDF so far: 106 MB


class OParlClient:
    def __init__(
        self,
        *,
        user_agent: str,
        allowed_hosts: Collection[str],
        delay_seconds: float = 0.0,
        timeout_seconds: float = 60.0,
        retries: int = 3,
    ) -> None:
        # Redirects are followed by hand in _get_once so each hop is checked.
        self._http = httpx.Client(
            headers={"User-Agent": user_agent}, timeout=timeout_seconds
        )
        self._allowed_hosts = frozenset(host.lower() for host in allowed_hosts)
        self._delay_seconds = delay_seconds
        self._retries = retries

    @classmethod
    def for_bvv(cls, bvv: BVV) -> OParlClient:
        """A client that only fetches from the host of the BVV's System endpoint."""
        return cls(
            user_agent=settings.HTTP_USER_AGENT,
            allowed_hosts={urlsplit(bvv.api_url).hostname or ""},
            delay_seconds=settings.OPARL_REQUEST_DELAY_SECONDS,
        )

    def get_json(
        self, url: str, params: dict[str, str] | None = None
    ) -> dict[str, Any]:
        _, body = self._get(
            url, params, accept="application/json", max_bytes=MAX_JSON_BYTES
        )
        # ALLRIS emits raw control characters (e.g. newlines) inside strings.
        return json.loads(body, strict=False)

    def iter_list(
        self,
        url: str,
        params: dict[str, str] | None = None,
        max_pages: int | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Yield the objects of an OParl list, following ``links.next``."""
        page_url: str | None = url
        pages = 0
        while page_url and (max_pages is None or pages < max_pages):
            page = self.get_json(page_url, params)
            pages += 1
            yield from page.get("data", [])
            page_url = (page.get("links") or {}).get("next")
            params = None  # next links already carry the query

    def iter_pages_newest_first(self, url: str, pages: int) -> Iterator[dict[str, Any]]:
        """Yield objects from the last ``pages`` list pages, newest page first.

        ALLRIS lists are ordered oldest first and expose ``p=<n>`` page numbers
        but no total count, so the last page is found by probing; a page past
        the end answers 200 with an empty list.
        """
        last = self._last_page_number(url)
        for number in range(last, max(last - pages, 0), -1):
            yield from self.get_json(_page_url(url, number)).get("data", [])

    def _last_page_number(self, url: str) -> int:
        def has_data(number: int) -> bool:
            return bool(self.get_json(_page_url(url, number)).get("data"))

        low, high = 1, 2
        while has_data(high):
            low, high = high, high * 2
        while low + 1 < high:
            middle = (low + high) // 2
            if has_data(middle):
                low = middle
            else:
                high = middle
        return low

    def download(self, url: str) -> tuple[bytes, str]:
        response, body = self._get(
            url, None, accept="*/*", max_bytes=MAX_DOWNLOAD_BYTES
        )
        return body, response.headers.get("content-type", "")

    def _get(
        self,
        url: str,
        params: dict[str, str] | None,
        *,
        accept: str,
        max_bytes: int,
    ) -> tuple[httpx.Response, bytes]:
        for attempt in range(self._retries + 1):
            if self._delay_seconds:
                time.sleep(self._delay_seconds)
            try:
                response, body = self._get_once(url, params, accept, max_bytes)
            except httpx.TransportError:
                if attempt == self._retries:
                    raise
            else:
                if (
                    response.status_code not in RETRY_STATUS_CODES
                    or attempt == self._retries
                ):
                    response.raise_for_status()
                    return response, body
            time.sleep(2**attempt)
        raise AssertionError("unreachable")

    def _get_once(
        self, url: str, params: dict[str, str] | None, accept: str, max_bytes: int
    ) -> tuple[httpx.Response, bytes]:
        for _ in range(MAX_REDIRECTS + 1):
            self._check_url(url)
            with self._http.stream(
                "GET", url, params=params, headers={"Accept": accept}
            ) as response:
                if not response.is_redirect:
                    return response, _read_capped(response, max_bytes)
                url = str(response.url.join(response.headers["Location"]))
                params = None
        raise httpx.TooManyRedirects(
            f"More than {MAX_REDIRECTS} redirects.", request=response.request
        )

    def _check_url(self, url: str) -> None:
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.hostname not in self._allowed_hosts:
            raise ValueError(
                f"Refusing to fetch {url!r}: not https on an allowed host."
            )


def _read_capped(response: httpx.Response, max_bytes: int) -> bytes:
    declared = response.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > max_bytes:
        raise ValueError(f"Response of {declared} bytes exceeds {max_bytes}.")
    body = bytearray()
    for chunk in response.iter_bytes():
        body += chunk
        if len(body) > max_bytes:
            raise ValueError(f"Response exceeds {max_bytes} bytes.")
    return bytes(body)


def _page_url(url: str, number: int) -> str:
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}p={number}"
