"""Step: give each current output one or two topics from the fixed list."""

from __future__ import annotations

from django.conf import settings

from kiezrausch.bvvs.models import BVV
from kiezrausch.extractions.current import current_outputs
from kiezrausch.extractions.models import TopicAssignment
from kiezrausch.extractions.schemas import json_schema
from kiezrausch.pipelines import llm
from kiezrausch.pipelines.attempts import run_attempt
from kiezrausch.pipelines.models import PipelineAttempt
from kiezrausch.pipelines.prompts import findings as findings_prompt
from kiezrausch.pipelines.prompts import topics as prompt

CLASSIFY_TOPICS_VERSION = 1


def classify_topics(
    bvv: BVV,
    *,
    limit: int | None = None,
    model: str | None = None,
    rerun: bool = False,
    max_usd: float | None = None,
) -> PipelineAttempt:
    """Pick topics for the BVV's current outputs that have none for this prompt."""
    model = model or settings.EXTRACTION_MODEL
    if max_usd is None:
        max_usd = settings.MAX_USD_TOPICS
    llm.require_priced(model)
    with run_attempt(
        "topics.classify_topics",
        CLASSIFY_TOPICS_VERSION,
        bvv=bvv,
        inputs={"bvv": bvv.pk},
        config={
            "limit": limit, "rerun": rerun, "max_usd": max_usd, "model": model,
            "prompt_version": prompt.VERSION,
        },
    ) as run:  # fmt: skip
        todo = [
            o
            for o in current_outputs(bvv, findings_prompt.VERSION)
            if rerun
            or not o.topic_assignments.filter(
                model=model, prompt_version=prompt.VERSION
            ).exists()
        ]
        if limit:
            todo = todo[:limit]
        run.count("selected", len(todo))
        spent = 0.0
        for output in todo:
            if max_usd is not None and spent >= max_usd:
                run.count("stopped_at_budget")
                break
            usage = None
            try:
                data, usage = llm.extract_structured(
                    system=prompt.SYSTEM,
                    user=prompt.build_user(
                        output.paper_version.name, output.output["data"]
                    ),
                    schema=json_schema(prompt.OUTPUT_MODEL),
                    tool_name="record_topics",
                    tool_description=prompt.OUTPUT_MODEL.__doc__ or "",
                    model=model,
                    max_tokens=300,
                )
                topics = prompt.OUTPUT_MODEL.model_validate(data).topics
            except Exception as exc:
                run.item_error(f"ExtractionOutput {output.pk}", exc)
                usage = usage or getattr(exc, "usage", None)  # billed even if unusable
            else:
                TopicAssignment.objects.create(
                    output=output, attempt=run.attempt, provider=llm.PROVIDER,
                    model=model, prompt_version=prompt.VERSION, topics=topics,
                    usage=usage,
                )  # fmt: skip
                run.count("assigned")
            if usage:
                run.count("input_tokens", usage.get("input_tokens", 0))
                run.count("output_tokens", usage.get("output_tokens", 0))
                spent += llm.estimate_usd(usage, model) or 0.0
            run.tick(save_every=5)
    return run.attempt
