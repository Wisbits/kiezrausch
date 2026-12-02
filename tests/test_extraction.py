"""Invariants of extract_findings: reruns, spending cap, retry, billed failures."""

import pytest

from kiezrausch.bvvs.models import BVV
from kiezrausch.extractions.models import DocumentText, ExtractionOutput
from kiezrausch.pipelines import extraction, llm
from kiezrausch.pipelines.models import PipelineAttempt
from kiezrausch.sources.models import (
    File,
    FileVersion,
    Paper,
    PaperFile,
    PaperVersion,
    StoredPdf,
)
from test_schemas import VALID_PAPER_ANALYSIS

MODEL = "claude-haiku-4-5"
# 10,000 input tokens at Haiku list price: 0.01 USD per call.
USAGE = {"model": MODEL, "input_tokens": 10_000, "output_tokens": 0}


@pytest.fixture
def bvv(db):
    return BVV.objects.get_or_create(name="Pankow")[0]


def add_papers(bvv, count, text="=== Seite 1 ===\nText"):
    attempt = PipelineAttempt.objects.create(step="test", step_version=1)
    for number in range(count):
        paper = Paper.objects.create(bvv=bvv, oparl_id=f"https://x.example/p/{number}")
        version = PaperVersion.objects.create(
            paper=paper,
            attempt=attempt,
            content_hash=str(number),
            reference=f"IX-{number}",
        )
        paper.current_version = version
        paper.save()
        pdf = StoredPdf.objects.create(sha256=f"{number:064}", path="x", size=1)
        file = File.objects.create(oparl_id=f"https://x.example/f/{number}")
        file_version = FileVersion.objects.create(
            file=file, attempt=attempt, content_hash="f", stored_pdf=pdf
        )
        PaperFile.objects.create(
            paper_version=version, file_version=file_version, role="main"
        )
        DocumentText.objects.create(
            stored_pdf=pdf, attempt=attempt, extractor="t", page_count=1, text=text
        )


def fake_model(monkeypatch, replies):
    """Answer successive calls with "valid", "invalid" or "fail"; return the call log."""
    calls = []

    def extract_structured(**kwargs):
        reply = replies[len(calls)]
        calls.append(kwargs)
        if reply == "fail":
            raise llm.CallFailed("max_tokens", USAGE)
        return (VALID_PAPER_ANALYSIS if reply == "valid" else {"findings": "x"}), USAGE

    monkeypatch.setattr(llm, "extract_structured", extract_structured)
    return calls


# papers, replies, options, calls, outputs, stats that must hold
CASES = {
    "all valid": (2, ["valid"] * 2, {}, 2, 2, {"outputs": 2}),
    "cap stops the run": (
        3,
        ["valid"] * 3,
        {"max_usd": 0.015},
        2,
        2,
        {"stopped_at_budget": 1},
    ),
    "one retry when invalid": (1, ["invalid", "valid"], {}, 2, 2, {"retries": 1}),
    "no second retry": (1, ["invalid"] * 3, {}, 2, 2, {"invalid_outputs": 2}),
    "retry respects the cap": (1, ["invalid"] * 2, {"max_usd": 0.01}, 1, 1, {}),
    "billed failure counts": (
        2,
        ["fail", "valid"],
        {"max_usd": 0.01},
        1,
        0,
        {"input_tokens": 10_000, "stopped_at_budget": 1},
    ),
}


@pytest.mark.parametrize("name", CASES)
def test_extract_findings_spending_and_retry(name, bvv, monkeypatch):
    papers, replies, options, calls, outputs, stats = CASES[name]
    add_papers(bvv, papers)
    log = fake_model(monkeypatch, replies)

    attempt = extraction.extract_findings(bvv, **options)

    assert len(log) == calls
    assert ExtractionOutput.objects.count() == outputs
    assert stats.items() <= attempt.stats.items()


def test_existing_output_is_skipped_and_rerun_adds_instead_of_overwriting(
    bvv, monkeypatch
):
    add_papers(bvv, 1)
    log = fake_model(monkeypatch, ["valid"] * 3)

    extraction.extract_findings(bvv)
    assert extraction.extract_findings(bvv).stats["selected"] == 0
    extraction.extract_findings(bvv, rerun=True)

    assert len(log) == 2
    assert ExtractionOutput.objects.count() == 2


def test_unpriced_model_with_cap_is_refused_and_long_text_is_not_sent(bvv, monkeypatch):
    add_papers(bvv, 1, text="x" * (extraction.MAX_INPUT_CHARS + 1))
    log = fake_model(monkeypatch, ["valid"])

    with pytest.raises(ValueError, match="No list price"):
        extraction.extract_findings(bvv, model="some-model", max_usd=1.0)
    attempt = extraction.extract_findings(bvv)

    assert log == []
    assert "Too long" in attempt.item_errors[0]["error"]


def new_version(old, **changes):
    """A later source version of the same paper, linked to the same file."""
    fields = {
        "reference": old.reference,
        "name": old.name,
        "paper_type": old.paper_type,
    }
    version = PaperVersion.objects.create(
        paper=old.paper,
        attempt=old.attempt,
        content_hash="new",
        **{**fields, **changes},
    )
    for link in old.file_links.all():
        PaperFile.objects.create(
            paper_version=version, file_version=link.file_version, role=link.role
        )
    old.paper.current_version = version
    old.paper.save()
    return version


# changes to the new version, options, whether the model is called again
REUSE_CASES = {
    "same input": ({}, {}, False),
    "changed title": ({"name": "Neuer Titel"}, {}, True),
    "changed type": ({"paper_type": "Antrag"}, {}, True),
    "rerun bypasses reuse": ({}, {"rerun": True}, True),
}


@pytest.mark.parametrize("name", REUSE_CASES)
def test_identical_input_reuses_output_instead_of_calling_the_model(
    name, bvv, monkeypatch
):
    changes, options, called = REUSE_CASES[name]
    add_papers(bvv, 1)
    log = fake_model(monkeypatch, ["valid", "valid"])
    extraction.extract_findings(bvv)
    first = ExtractionOutput.objects.get()
    version = new_version(first.paper_version, **changes)

    attempt = extraction.extract_findings(bvv, **options)

    assert len(log) == 1 + called
    latest = ExtractionOutput.objects.get(paper_version=version)
    assert (latest.reused_from_id, attempt.stats.get("reused", 0)) == (
        (None, 0) if called else (first.pk, 1)
    )
    assert latest.output == first.output and list(latest.input_texts.all()) == list(
        first.input_texts.all()
    )
