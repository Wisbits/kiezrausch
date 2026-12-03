"""Topic assignment: fixed vocabulary, no repeat work, append-only, billed failures."""

import pytest

from kiezrausch.bvvs.models import BVV
from kiezrausch.extractions.models import TopicAssignment
from kiezrausch.pipelines import llm, topics
from factories import make_output
from test_schemas import VALID_PAPER_ANALYSIS

MODEL = "claude-haiku-4-5"
USAGE = {"model": MODEL, "input_tokens": 10_000, "output_tokens": 0}  # 0.01 USD


@pytest.fixture
def setup(monkeypatch, db):
    monkeypatch.setattr(topics.findings_prompt, "VERSION", "v")
    make_output({"data": VALID_PAPER_ANALYSIS, "validation_errors": []})
    calls = []

    def reply(**kwargs):
        calls.append(kwargs)
        return {"topics": ["Verkehr & Mobilität"]}, USAGE

    monkeypatch.setattr(llm, "extract_structured", reply)
    return BVV.objects.get_or_create(name="Pankow")[0], calls


def test_topics_are_assigned_once_and_appended_on_rerun(setup):
    bvv, calls = setup

    topics.classify_topics(bvv)
    topics.classify_topics(bvv)
    assert len(calls) == 1
    assert TopicAssignment.objects.get().topics == ["Verkehr & Mobilität"]

    topics.classify_topics(bvv, rerun=True)
    assert TopicAssignment.objects.count() == 2  # earlier answer kept


def test_reply_outside_the_vocabulary_is_an_item_error_but_still_counts_cost(
    setup, monkeypatch
):
    bvv, _ = setup
    monkeypatch.setattr(
        llm, "extract_structured", lambda **kw: ({"topics": ["Astrologie"]}, USAGE)
    )

    attempt = topics.classify_topics(bvv, max_usd=1)

    assert TopicAssignment.objects.count() == 0
    assert attempt.stats["item_errors"] == 1
    assert attempt.stats["input_tokens"] == 10_000


def test_a_run_without_an_explicit_cap_uses_the_config_cap(setup, settings):
    bvv, _ = setup
    settings.MAX_USD_TOPICS = 0.25

    assert topics.classify_topics(bvv).config["max_usd"] == 0.25
    assert topics.classify_topics(bvv, max_usd=1, rerun=True).config["max_usd"] == 1
