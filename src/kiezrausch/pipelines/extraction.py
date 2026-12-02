"""Extraction steps: local PDF text, then model output per paper version."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from typing import Any

import pypdf
from django.conf import settings
from django.db.models import Exists, F, Max, OuterRef
from pydantic import BaseModel, ValidationError

from kiezrausch.bvvs.models import BVV
from kiezrausch.extractions.models import DocumentText, ExtractionOutput
from kiezrausch.extractions.schemas import json_schema
from kiezrausch.pipelines import llm
from kiezrausch.pipelines.attempts import AttemptRun, run_attempt
from kiezrausch.pipelines.models import PipelineAttempt
from kiezrausch.pipelines.prompts import findings as findings_prompt
from kiezrausch.sources.models import PaperFile, PaperVersion, StoredPdf

EXTRACT_TEXT_VERSION = 1
EXTRACT_FINDINGS_VERSION = 2
PAGE_MARKER = "=== Seite {number} ==="
MAX_INPUT_CHARS = 120_000
MAX_PDF_PAGES = 2_000  # largest stored PDF so far: 873 pages
LOW_TEXT_CHARS_PER_PAGE = 200


# --- Step: extract_text ----------------------------------------------------


def extract_text(
    bvv: BVV, *, limit: int | None = None, rerun: bool = False, newest: bool = False
) -> PipelineAttempt:
    """Extract page-marked text from the BVV's stored PDFs.

    ``newest`` takes PDFs of the most recently created papers first.
    """
    extractor = f"pypdf {pypdf.__version__}"
    with run_attempt(
        "extraction.extract_text",
        EXTRACT_TEXT_VERSION,
        bvv=bvv,
        inputs={"bvv": bvv.pk},
        config={
            "limit": limit,
            "rerun": rerun,
            "newest": newest,
            "extractor": extractor,
        },
    ) as run:
        pdfs = StoredPdf.objects.filter(
            file_versions__paper_links__paper_version__paper__bvv=bvv
        ).annotate(
            paper_created=Max(
                "file_versions__paper_links__paper_version__source_created"
            )
        )
        if not rerun:
            pdfs = pdfs.exclude(texts__extractor=extractor)
        pdfs = pdfs.order_by(*(("-paper_created", "-pk") if newest else ("pk",)))
        if limit:
            pdfs = pdfs[:limit]
        pdfs = list(pdfs)
        run.count("selected", len(pdfs))
        for pdf in pdfs:
            try:
                pages = _read_pages(pdf)
            except Exception as exc:
                run.item_error(pdf.sha256, exc)
            else:
                DocumentText.objects.create(
                    stored_pdf=pdf,
                    attempt=run.attempt,
                    extractor=extractor,
                    page_count=len(pages),
                    text="\n\n".join(
                        f"{PAGE_MARKER.format(number=n)}\n{page}"
                        for n, page in enumerate(pages, 1)
                    ),
                )
                run.count("texts")
                if sum(len(p) for p in pages) < LOW_TEXT_CHARS_PER_PAGE * max(
                    len(pages), 1
                ):
                    run.count("low_text_possibly_scanned")
            run.tick()
    return run.attempt


def _read_pages(pdf: StoredPdf) -> list[str]:
    reader = pypdf.PdfReader(settings.DATA_DIR / pdf.path)
    if len(reader.pages) > MAX_PDF_PAGES:
        raise ValueError(f"PDF has {len(reader.pages)} pages, limit {MAX_PDF_PAGES}.")
    return [(page.extract_text() or "").strip() for page in reader.pages]


# --- Step: extract_findings ------------------------------------------------


def extract_findings(
    bvv: BVV,
    *,
    limit: int | None = None,
    model: str | None = None,
    rerun: bool = False,
    paper_version_ids: Sequence[int] | None = None,
    newest: bool = False,
    max_usd: float | None = None,
) -> PipelineAttempt:
    """Run the findings prompt on the main-file text of paper versions.

    Without explicit IDs, processes the BVV's current, non-deleted versions that
    have main-file text and no output yet for this model and prompt version.
    ``newest`` takes the most recently created source versions first.
    ``max_usd`` stops the run once the estimated spend reaches the cap.
    """
    model = model or settings.EXTRACTION_MODEL
    if max_usd is None:
        max_usd = settings.MAX_USD_FINDINGS
    prompt = findings_prompt
    with run_attempt(
        "extraction.extract_findings",
        EXTRACT_FINDINGS_VERSION,
        bvv=bvv,
        inputs={"bvv": bvv.pk, "paper_versions": list(paper_version_ids or [])},
        config={
            "limit": limit,
            "rerun": rerun,
            "provider": llm.PROVIDER,
            "model": model,
            "prompt_version": prompt.VERSION,
            "output_model": prompt.OUTPUT_MODEL.__name__,
            "max_input_chars": MAX_INPUT_CHARS,
            "newest": newest,
            "max_usd": max_usd,
        },
    ) as run:
        llm.require_priced(model)
        versions = PaperVersion.objects.filter(
            paper__bvv=bvv,
            file_links__role=PaperFile.Role.MAIN,
            file_links__file_version__stored_pdf__texts__isnull=False,
        )
        if paper_version_ids:
            versions = versions.filter(pk__in=paper_version_ids)
        else:
            versions = versions.filter(paper__current_version=F("pk"), deleted=False)
        if not rerun:
            versions = versions.exclude(
                Exists(
                    ExtractionOutput.objects.filter(
                        paper_version=OuterRef("pk"),
                        model=model,
                        prompt_version=prompt.VERSION,
                    )
                )
            )
        order = ("-source_created", "-pk") if newest else ("pk",)
        versions = versions.distinct().order_by(*order)
        if limit:
            versions = versions[:limit]
        versions = list(versions)
        run.count("selected", len(versions))
        spent = 0.0
        for version in versions:
            if max_usd is not None and spent >= max_usd:
                run.count("stopped_at_budget")
                break
            text = _main_text_or_none(version, run)
            if text is None:
                continue
            if len(text.text) > MAX_INPUT_CHARS:
                run.item_error(
                    f"PaperVersion {version.pk}",
                    ValueError(f"Too long: {len(text.text)} characters, not sent."),
                )
                continue
            user = prompt.build_user(version, text.text)
            earlier = (
                None
                if rerun
                else _reusable_output(
                    model,
                    prompt.VERSION,
                    _input_hash(prompt.SYSTEM, user, prompt.OUTPUT_MODEL),
                )
            )
            if earlier:
                _record_reuse(run, version, earlier)
                continue
            for _ in range(2):  # one retry when the reply does not match the schema
                usage, invalid = _call_and_store(
                    run,
                    version,
                    text,
                    system=prompt.SYSTEM,
                    user=user,
                    model=model,
                    prompt_version=prompt.VERSION,
                    output_model=prompt.OUTPUT_MODEL,
                    max_tokens=8192,
                )
                spent += llm.estimate_usd(usage or {}, model) or 0.0
                if not invalid or (max_usd is not None and spent >= max_usd):
                    break
                run.count("retries")
            run.tick(save_every=5)
    return run.attempt


# --- Shared helpers ----------------------------------------------------------


def _call_and_store(
    run: AttemptRun,
    version: PaperVersion,
    text: DocumentText,
    *,
    system: str,
    user: str,
    model: str,
    prompt_version: str,
    output_model: type[BaseModel],
    max_tokens: int,
) -> tuple[dict[str, Any] | None, bool]:
    """Call the model once and store the reply; failures become item errors.

    Returns the call's usage (None if the call failed before billing) and whether
    the stored reply failed schema validation.

    Replies are stored as ``{"data": ..., "validation_errors": [...]}`` so an
    invalid reply stays inspectable.
    """
    try:
        data, usage = llm.extract_structured(
            system=system,
            user=user,
            schema=json_schema(output_model),
            tool_name=f"record_{output_model.__name__.lower()}",
            tool_description=output_model.__doc__ or output_model.__name__,
            model=model,
            max_tokens=max_tokens,
        )
        output = {
            "data": data,
            "validation_errors": _validation_errors(output_model, data),
        }
        record = ExtractionOutput.objects.create(
            paper_version=version,
            attempt=run.attempt,
            provider=llm.PROVIDER,
            model=model,
            prompt_version=prompt_version,
            input_truncated=len(text.text) > MAX_INPUT_CHARS,
            input_hash=_input_hash(system, user, output_model),
            output=output,
            usage=usage,
        )
        record.input_texts.add(text)
    except Exception as exc:
        run.item_error(f"PaperVersion {version.pk}", exc)
        usage = getattr(exc, "usage", None)  # a failed call may still have cost money
        if usage:
            run.count("input_tokens", usage.get("input_tokens", 0))
            run.count("output_tokens", usage.get("output_tokens", 0))
        return usage, False
    run.count("outputs")
    run.count("input_tokens", usage.get("input_tokens", 0))
    run.count("output_tokens", usage.get("output_tokens", 0))
    invalid = bool(output.get("validation_errors"))
    if invalid:
        run.count("invalid_outputs")
    return usage, invalid


def _input_hash(system: str, user: str, output_model: type[BaseModel]) -> str:
    encoded = json.dumps(
        [system, user, json_schema(output_model)], sort_keys=True, ensure_ascii=False
    )
    return hashlib.sha256(encoded.encode()).hexdigest()


def _reusable_output(
    model: str, prompt_version: str, input_hash: str
) -> ExtractionOutput | None:
    """The earliest schema-valid output for exactly this input, if one exists."""
    candidates = ExtractionOutput.objects.filter(
        model=model,
        prompt_version=prompt_version,
        input_hash=input_hash,
        reused_from=None,
    ).order_by("pk")
    return next((o for o in candidates if not o.output.get("validation_errors")), None)


def _record_reuse(
    run: AttemptRun, version: PaperVersion, earlier: ExtractionOutput
) -> None:
    """Give a paper version its own output record without calling the model."""
    record = ExtractionOutput.objects.create(
        paper_version=version,
        attempt=run.attempt,
        provider=earlier.provider,
        model=earlier.model,
        prompt_version=earlier.prompt_version,
        input_truncated=earlier.input_truncated,
        input_hash=earlier.input_hash,
        reused_from=earlier,
        output=earlier.output,
    )
    record.input_texts.set(earlier.input_texts.all())
    run.count("reused")


def _validation_errors(
    output_model: type[BaseModel], data: dict[str, Any]
) -> list[str]:
    try:
        output_model.model_validate(data)
    except ValidationError as exc:
        return [
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in exc.errors()
        ]
    return []


def _main_text_or_none(version: PaperVersion, run: AttemptRun) -> DocumentText | None:
    try:
        link = version.file_links.select_related("file_version__stored_pdf").get(
            role=PaperFile.Role.MAIN
        )
        pdf = link.file_version.stored_pdf
        text = pdf.texts.order_by("-pk").first() if pdf else None
        if text is None:
            raise ValueError("Main file has no extracted text yet.")
    except Exception as exc:
        run.item_error(f"PaperVersion {version.pk}", exc)
        return None
    return text
