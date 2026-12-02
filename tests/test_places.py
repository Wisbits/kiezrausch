"""Place resolution: the district filter, street merging, and not asking twice."""

import pytest

from kiezrausch.bvvs.models import BVV
from kiezrausch.extractions.models import PlaceResolution
from kiezrausch.pipelines import geocoding, places
from factories import make_output
from test_schemas import VALID_PAPER_ANALYSIS


def result(road, borough, lat, lon, *, kind="road", number="", box=0.0005):
    address = {"road": road, "borough": borough}
    if number:
        address["house_number"] = number
    return {
        "osm_type": "way", "osm_id": int(lat * 1e6), "display_name": road,
        "addresstype": kind, "lat": str(lat), "lon": str(lon), "address": address,
        "boundingbox": [str(lat - box), str(lat + box), str(lon - box), str(lon + box)],
    }  # fmt: skip


# name -> (nominatim results, status, precision)
CHOICES = {
    "nothing found": ([], "unresolved", ""),
    "only other districts": (
        [result("Wiener Straße", "Mitte", 52.5, 13.4)],
        "unresolved",
        "",
    ),
    "street ways merge to one central point": (
        [
            result("Wiener Straße", "Mitte", 52.6, 13.3),
            result("Wiener Straße", "Pankow", 52.50, 13.40),
            result("Wiener Straße", "Pankow", 52.51, 13.42),
        ],
        "resolved",
        "street",
    ),
    "same street name far apart is ambiguous": (
        [
            result("Hauptstraße", "Pankow", 52.50, 13.30),
            result("Hauptstraße", "Pankow", 52.60, 13.50),
        ],
        "ambiguous",
        "",
    ),
    "house number is an address": (
        [result("Revaler Straße", "Pankow", 52.5, 13.45, kind="building", number="99")],
        "resolved",
        "address",
    ),
    "park is a place": (
        [result("Görlitzer Park", "Pankow", 52.49, 13.43, kind="leisure")],
        "resolved",
        "place",
    ),
}


@pytest.mark.parametrize("name", CHOICES)
def test_choose(name):
    results, status, precision = CHOICES[name]
    chosen = geocoding.choose("Pankow", results)
    assert (chosen["status"], chosen["precision"]) == (status, precision)
    assert (chosen["lat"] is not None) == (status == "resolved")
    assert len(chosen["candidates"]) == len(results)  # nothing is dropped


class FakeClient:
    def __init__(self, fail=False):
        self.queries, self.fail = [], fail

    def search(self, query):
        self.queries.append(query)
        if self.fail:
            raise RuntimeError("503")
        return [result("Proskauer Straße", "Pankow", 52.51, 13.45)]


@pytest.fixture
def current_prompt(monkeypatch):
    monkeypatch.setattr(places.findings_prompt, "VERSION", "v")


def test_resolution_is_asked_once_appended_on_rerun_and_failures_leave_no_record(
    current_prompt, db
):
    analysis = {
        **VALID_PAPER_ANALYSIS,
        "findings": [
            *VALID_PAPER_ANALYSIS["findings"],
            {**VALID_PAPER_ANALYSIS["findings"][0], "place_kind": "area"},  # skipped
        ],
    }
    make_output({"data": analysis, "validation_errors": []})
    bvv = BVV.objects.get(name="Pankow")

    broken = FakeClient(fail=True)
    attempt = places.resolve_places(bvv, client=broken)
    assert attempt.stats["item_errors"] == 1 and PlaceResolution.objects.count() == 0

    client = FakeClient()
    places.resolve_places(bvv, client=client)
    places.resolve_places(bvv, client=client)  # nothing left to do
    assert client.queries == ["Proskauer Straße, Pankow, Berlin"]
    assert PlaceResolution.objects.get().status == "resolved"

    places.resolve_places(bvv, client=client, rerun=True)
    assert PlaceResolution.objects.count() == 2  # earlier answer kept
