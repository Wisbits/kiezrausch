"""Place resolution: Nominatim lookup and the choice among its candidates."""

from __future__ import annotations

import math
import time
from typing import Any

import httpx
from django.conf import settings

# Place kinds worth a lookup; areas and "other" would yield a misleading pin.
GEOCODABLE = {
    "address",
    "street",
    "street_section",
    "intersection",
    "square",
    "park",
    "building_or_site",
}
MAX_STREET_SPREAD_KM = 3.0


class Nominatim:
    """Public Nominatim: low volume, operator-triggered, one request per second."""

    def __init__(self, url: str, user_agent: str, delay_seconds: float = 1.1) -> None:
        self._url = url
        self._http = httpx.Client(headers={"User-Agent": user_agent}, timeout=30)
        self._delay = delay_seconds
        self._last = 0.0

    @classmethod
    def from_settings(cls) -> Nominatim:
        return cls(settings.NOMINATIM_URL, settings.HTTP_USER_AGENT)

    def search(self, query: str) -> list[dict[str, Any]]:
        wait = self._last + self._delay - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        response = self._http.get(
            self._url,
            params={
                "q": query,
                "format": "jsonv2",
                "addressdetails": 1,
                "limit": 5,
                "countrycodes": "de",
            },
        )
        self._last = time.monotonic()
        response.raise_for_status()
        return response.json()


def _candidate(result: dict[str, Any]) -> dict[str, Any]:
    address = result.get("address", {})
    south, north, west, east = (float(v) for v in result["boundingbox"])
    return {
        "osm": f"{result['osm_type']}/{result['osm_id']}",
        "display_name": result["display_name"],
        "addresstype": result.get("addresstype", ""),
        "lat": float(result["lat"]),
        "lon": float(result["lon"]),
        "bbox": [south, north, west, east],
        "borough": address.get("borough", ""),
        "road": address.get("road", ""),
        "house_number": address.get("house_number", ""),
    }


def _spread_km(south: float, north: float, west: float, east: float) -> float:
    dy = (north - south) * 111.0
    dx = (east - west) * 111.0 * math.cos(math.radians((north + south) / 2))
    return math.hypot(dx, dy)


def choose(district: str, results: list[dict[str, Any]]) -> dict[str, Any]:
    """Pick a point for one place from Nominatim results, only inside the district.

    Returns ``status``, ``precision``, ``lat``, ``lon`` and all ``candidates``.
    Streets come back as several ways; their combined box gives one central
    point (precision "street"). A street spread over more than a few kilometres
    is ambiguous: it is probably several streets with the same name.
    """
    candidates = [_candidate(r) for r in results]
    inside = [c for c in candidates if c["borough"] == district]
    out: dict[str, Any] = {"candidates": candidates, "precision": "", "lat": None, "lon": None}  # fmt: skip
    if not inside:
        return {**out, "status": "unresolved"}
    first = inside[0]
    if first["addresstype"] == "road":
        ways = [
            c for c in inside if c["addresstype"] == "road" and c["road"] == first["road"]
        ]  # fmt: skip
        south = min(c["bbox"][0] for c in ways)
        north = max(c["bbox"][1] for c in ways)
        west = min(c["bbox"][2] for c in ways)
        east = max(c["bbox"][3] for c in ways)
        if _spread_km(south, north, west, east) > MAX_STREET_SPREAD_KM:
            return {**out, "status": "ambiguous"}
        return {
            **out,
            "status": "resolved",
            "precision": "street",
            "lat": (south + north) / 2,
            "lon": (west + east) / 2,
        }
    return {
        **out,
        "status": "resolved",
        "precision": "address" if first["house_number"] else "place",
        "lat": first["lat"],
        "lon": first["lon"],
    }
