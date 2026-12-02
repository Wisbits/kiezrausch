"""Invariants of OParl ingestion: reruns add nothing, changes add versions, history stays."""

import pytest

from kiezrausch.bvvs.models import BVV
from kiezrausch.pipelines.sourcing import download_pdfs, ingest_papers
from kiezrausch.pipelines.steps import run_step
from kiezrausch.sources.models import FileVersion, Paper, PaperVersion

SYSTEM_URL = "https://oparl.example/system"


def paper(
    *,
    number=1,
    created=None,
    modified="2026-09-01T10:00:00+02:00",
    name="Radweg Proskauer Straße",
    deleted=False,
):
    return {
        "id": f"https://oparl.example/paper/{number}",
        "created": created,
        "reference": "DS/0001/VI",
        "name": name,
        "modified": modified,
        "deleted": deleted,
        "mainFile": {
            "id": f"https://oparl.example/file/{number}",
            "mimeType": "application/pdf",
            "accessUrl": f"https://oparl.example/file/{number}.pdf",
            "modified": "2026-09-01T10:00:00+02:00",
        },
    }


class FakeOParlClient:
    def __init__(self, papers):
        self.papers = papers

    def get_json(self, url, params=None):
        assert url == SYSTEM_URL
        return {"body": "https://oparl.example/bodies"}

    def iter_list(self, url, params=None, max_pages=None):
        if url.endswith("/bodies"):
            return iter([{"paper": "https://oparl.example/papers"}])
        return iter(self.papers)


@pytest.fixture
def bvv(db):
    return BVV.objects.create(
        name="Test-BVV", website_url="https://bvv.example", api_url=SYSTEM_URL
    )


def ingest(bvv, *papers):
    return ingest_papers(bvv, client=FakeOParlClient(list(papers)))


def test_identical_rerun_records_no_new_versions(bvv):
    ingest(bvv, paper())
    attempt = ingest(bvv, paper())

    assert attempt.stats == {"bodies": 1, "selected": 1, "papers_unchanged": 1}
    assert PaperVersion.objects.count() == 1
    assert FileVersion.objects.count() == 1


def test_changes_and_deletion_preserve_earlier_versions(bvv):
    ingest(bvv, paper())
    ingest(
        bvv,
        paper(
            modified="2026-09-02T09:00:00+02:00",
            name="Radweg Proskauer Straße, geändert",
        ),
    )
    ingest(bvv, paper(modified="2026-09-03T09:00:00+02:00", deleted=True))

    record = Paper.objects.get()
    history = list(record.versions.order_by("pk").values_list("name", "deleted"))
    assert history == [
        ("Radweg Proskauer Straße", False),
        ("Radweg Proskauer Straße, geändert", False),
        ("Radweg Proskauer Straße", True),
    ]
    assert record.current_version.deleted
    assert FileVersion.objects.count() == 1


def test_steps_refuse_sources_that_are_not_enabled(db):
    other = BVV.objects.get(name="Mitte")  # seeded by migration
    with pytest.raises(ValueError, match="not an enabled source"):
        run_step("download_pdfs", other, {})


def test_download_with_limit_takes_the_newest_papers_first(bvv):
    class Downloads:
        def __init__(self):
            self.urls = []

        def download(self, url):
            self.urls.append(url)
            return b"%PDF-1.7 " + url.encode(), "application/pdf"

    ingest(
        bvv,
        paper(number=1, created="2026-01-01T10:00:00+01:00"),
        paper(number=2, created="2026-09-01T10:00:00+02:00"),
        paper(number=3, created="2026-05-01T10:00:00+02:00"),
    )
    client = Downloads()

    download_pdfs(bvv, limit=2, newest=True, client=client)

    assert client.urls == [f"https://oparl.example/file/{n}.pdf" for n in (2, 3)]
