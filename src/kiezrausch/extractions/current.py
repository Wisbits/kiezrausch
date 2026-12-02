"""Which stored output counts as current for a paper."""

from __future__ import annotations

from kiezrausch.bvvs.models import BVV
from kiezrausch.extractions.models import ExtractionOutput


def current_outputs(bvv: BVV, prompt_version: str) -> list[ExtractionOutput]:
    """The newest schema-valid output per paper version, newest first."""
    latest: dict[int, ExtractionOutput] = {}
    for output in ExtractionOutput.objects.filter(
        paper_version__paper__bvv=bvv, prompt_version=prompt_version
    ).order_by("pk"):
        if output.output.get("data") and not output.output.get("validation_errors"):
            latest[output.paper_version_id] = output
    return sorted(latest.values(), key=lambda o: o.pk, reverse=True)
