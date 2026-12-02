"""Run one pipeline step: ``manage.py pipeline <step> --bvv <name> [options]``."""

from __future__ import annotations

import time
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from kiezrausch.bvvs.models import BVV
from kiezrausch.pipelines.steps import STEPS, run_step


class Command(BaseCommand):
    help = "Run one pipeline step and record it as a PipelineAttempt."

    def add_arguments(self, parser) -> None:
        parser.add_argument("step", choices=sorted(STEPS))
        parser.add_argument(
            "--bvv", required=True, help="BVV name, e.g. Friedrichshain-Kreuzberg"
        )
        parser.add_argument("--limit", type=int, help="Process at most N items")
        parser.add_argument(
            "--max-pages", type=int, help="ingest_papers: stop after N list pages"
        )
        parser.add_argument(
            "--newest-pages",
            type=int,
            help="ingest_papers: read only the last N list pages, newest first",
        )
        parser.add_argument(
            "--modified-since", help="ingest_papers: ISO timestamp filter"
        )
        parser.add_argument(
            "--model", help="extract_findings: override the extraction model"
        )
        parser.add_argument(
            "--paper-versions",
            type=int,
            nargs="+",
            help="extract_findings: explicit PaperVersion IDs",
        )
        parser.add_argument(
            "--newest",
            action="store_true",
            help="download_pdfs, extract_text, extract_findings: most recently created papers first",
        )
        parser.add_argument(
            "--max-usd",
            type=float,
            help="extract_findings, classify_topics: stop once the estimated spend "
            "reaches this cap (default: [llm] max_usd_* in config.toml)",
        )
        parser.add_argument(
            "--rerun",
            action="store_true",
            help="Create new outputs even if equivalent ones exist",
        )
        parser.add_argument(
            "--verbose",
            action="store_true",
            help="Print a line when the step starts and when it ends, with the time",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            bvv = BVV.objects.get(name=options["bvv"])
        except BVV.DoesNotExist as exc:
            raise CommandError(f"Unknown BVV {options['bvv']!r}.") from exc
        verbose = options["verbose"]
        started = time.monotonic()
        if verbose:
            self.stdout.write(
                f"{timezone.localtime():%H:%M:%S} start {options['step']} for {bvv.name}"
            )
        try:
            attempt = run_step(options["step"], bvv, options)
        except ValueError as exc:
            raise CommandError(exc) from exc
        if verbose:
            self.stdout.write(
                f"{timezone.localtime():%H:%M:%S} end {options['step']} "
                f"after {time.monotonic() - started:.1f}s"
            )
        self.stdout.write(f"{attempt} {attempt.stats}")
        if attempt.item_errors:
            self.stdout.write(
                f"{len(attempt.item_errors)} item errors recorded; see Admin › Pipeline attempts › {attempt.pk}."
            )
