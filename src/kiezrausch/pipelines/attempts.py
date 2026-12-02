"""Record every pipeline step execution as a PipelineAttempt."""

from __future__ import annotations

import subprocess
import traceback
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from django.conf import settings
from django.utils import timezone

from kiezrausch.bvvs.models import BVV
from kiezrausch.pipelines.models import PipelineAttempt

MAX_RECORDED_ITEM_ERRORS = 200


class AttemptRun:
    """Collects counts and item-level errors while a step runs."""

    def __init__(self, attempt: PipelineAttempt) -> None:
        self.attempt = attempt
        self.stats: Counter[str] = Counter()
        self._items_since_save = 0

    def count(self, key: str, amount: int = 1) -> None:
        self.stats[key] += amount

    def item_error(self, item: Any, exc: BaseException) -> None:
        """Record a failed item; the step continues with the next one."""
        self.count("item_errors")
        if len(self.attempt.item_errors) < MAX_RECORDED_ITEM_ERRORS:
            self.attempt.item_errors.append(
                {"item": str(item), "error": f"{type(exc).__name__}: {exc}"}
            )

    def tick(self, save_every: int = 25) -> None:
        """Persist progress periodically so a running attempt is visible in Admin."""
        self._items_since_save += 1
        if self._items_since_save >= save_every:
            self._items_since_save = 0
            self.save()

    def save(self, *extra_fields: str) -> None:
        self.attempt.stats = dict(self.stats)
        self.attempt.save(update_fields=["stats", "item_errors", *extra_fields])


@contextmanager
def run_attempt(
    step: str,
    step_version: int,
    *,
    bvv: BVV | None = None,
    inputs: dict[str, Any] | None = None,
    config: dict[str, Any] | None = None,
) -> Iterator[AttemptRun]:
    attempt = PipelineAttempt.objects.create(
        step=step,
        step_version=step_version,
        bvv=bvv,
        inputs=inputs or {},
        config=config or {},
        code_version=_code_version(),
    )
    run = AttemptRun(attempt)
    try:
        yield run
    except BaseException:
        attempt.status = PipelineAttempt.Status.FAILED
        attempt.error = traceback.format_exc()
        attempt.finished_at = timezone.now()
        run.save("status", "error", "finished_at")
        raise
    attempt.status = (
        PipelineAttempt.Status.PARTIAL
        if run.stats.get("item_errors")
        else PipelineAttempt.Status.SUCCEEDED
    )
    attempt.finished_at = timezone.now()
    run.save("status", "finished_at")


def _code_version() -> str:
    try:
        result = subprocess.run(
            ["git", "describe", "--always", "--dirty"],
            cwd=settings.BASE_DIR,
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip()
