"""Step: resolve the places named in extraction outputs to coordinates."""

from __future__ import annotations

from django.conf import settings

from kiezrausch.bvvs.models import BVV
from kiezrausch.extractions.current import current_outputs
from kiezrausch.extractions.models import ExtractionOutput, PlaceResolution
from kiezrausch.pipelines import geocoding
from kiezrausch.pipelines.attempts import run_attempt
from kiezrausch.pipelines.models import PipelineAttempt
from kiezrausch.pipelines.prompts import findings as findings_prompt

RESOLVE_PLACES_VERSION = 1


def resolve_places(
    bvv: BVV,
    *,
    limit: int | None = None,
    rerun: bool = False,
    client: geocoding.Nominatim | None = None,
) -> PipelineAttempt:
    """Look up every geocodable place of the BVV's current schema-valid outputs.

    A query that was already answered is not asked again (``rerun`` asks
    anyway). Failed lookups are item errors, not stored as "unresolved".
    """
    with run_attempt(
        "places.resolve_places",
        RESOLVE_PLACES_VERSION,
        bvv=bvv,
        inputs={"bvv": bvv.pk},
        config={"limit": limit, "rerun": rerun, "prompt_version": findings_prompt.VERSION},
    ) as run:  # fmt: skip
        todo = []
        for output in current_outputs(bvv, findings_prompt.VERSION):
            for index, finding in enumerate(output.output["data"]["findings"]):
                query = f"{finding['place_text']}, {bvv.name}, {settings.INSTANCE_CITY}"
                if finding["place_kind"] in geocoding.GEOCODABLE and (
                    rerun or not _resolved(output, index, query)
                ):
                    todo.append((output, index, finding["place_text"], query))
        if limit:
            todo = todo[:limit]
        run.count("selected", len(todo))
        client = client or geocoding.Nominatim.from_settings()
        answered: dict[str, dict] = {}
        for output, index, place_text, query in todo:
            try:
                if query not in answered:
                    answered[query] = geocoding.choose(bvv.name, client.search(query))
            except Exception as exc:
                run.item_error(f"{place_text} (output {output.pk})", exc)
                continue
            result = answered[query]
            PlaceResolution.objects.create(
                output=output,
                finding_index=index,
                attempt=run.attempt,
                place_text=place_text,
                query=query,
                status=result["status"],
                precision=result["precision"],
                lat=result["lat"],
                lon=result["lon"],
                candidates=result["candidates"],
            )
            run.count(result["status"])
            run.tick()
    return run.attempt


def _resolved(output: ExtractionOutput, index: int, query: str) -> bool:
    """Is this finding already resolved, or was this exact query answered before?"""
    return PlaceResolution.objects.filter(
        output=output, finding_index=index, query=query
    ).exists()
