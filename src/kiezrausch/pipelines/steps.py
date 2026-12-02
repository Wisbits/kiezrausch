"""The pipeline steps an operator can start, by name, with their options.

``manage.py pipeline`` starts steps through ``run_step``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.conf import settings

from kiezrausch.bvvs.models import BVV
from kiezrausch.pipelines import extraction, llm, places, sourcing, topics
from kiezrausch.pipelines.models import PipelineAttempt

Step = Callable[[BVV, dict[str, Any]], PipelineAttempt]

# Steps that call the model; they need an API key before they start.
LLM_STEPS = frozenset({"extract_findings", "classify_topics"})

STEPS: dict[str, Step] = {
    "ingest_papers": lambda bvv, o: sourcing.ingest_papers(
        bvv,
        max_pages=o.get("max_pages"),
        newest_pages=o.get("newest_pages"),
        modified_since=o.get("modified_since"),
    ),
    "download_pdfs": lambda bvv, o: sourcing.download_pdfs(
        bvv, limit=o.get("limit"), newest=bool(o.get("newest"))
    ),
    "extract_text": lambda bvv, o: extraction.extract_text(
        bvv,
        limit=o.get("limit"),
        rerun=bool(o.get("rerun")),
        newest=bool(o.get("newest")),
    ),
    "extract_findings": lambda bvv, o: extraction.extract_findings(
        bvv,
        limit=o.get("limit"),
        model=o.get("model"),
        rerun=bool(o.get("rerun")),
        paper_version_ids=o.get("paper_versions"),
        newest=bool(o.get("newest")),
        max_usd=o.get("max_usd"),
    ),
    "classify_topics": lambda bvv, o: topics.classify_topics(
        bvv,
        limit=o.get("limit"),
        model=o.get("model"),
        rerun=bool(o.get("rerun")),
        max_usd=o.get("max_usd"),
    ),
    "resolve_places": lambda bvv, o: places.resolve_places(
        bvv, limit=o.get("limit"), rerun=bool(o.get("rerun"))
    ),
}


def run_step(name: str, bvv: BVV, options: dict[str, Any]) -> PipelineAttempt:
    if bvv.name not in settings.ENABLED_SOURCES:
        raise ValueError(
            f"{bvv} is not an enabled source in config.toml "
            f"({', '.join(settings.ENABLED_SOURCES) or 'none enabled'})."
        )
    if name in LLM_STEPS:
        llm.require_api_key()
    return STEPS[name](bvv, options)
