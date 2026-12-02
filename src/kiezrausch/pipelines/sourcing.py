"""Sourcing steps: enumerate OParl Paper and File records, then store their PDFs.

See docs/oparl-paper-file-pipeline-contract.md for the selected properties.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from django.conf import settings
from django.db import transaction
from django.db.models import Exists, Max, OuterRef, Q
from django.utils.dateparse import parse_date, parse_datetime

from kiezrausch.bvvs.models import BVV
from kiezrausch.pipelines.attempts import run_attempt
from kiezrausch.pipelines.models import PipelineAttempt
from kiezrausch.pipelines.oparl import OParlClient
from kiezrausch.sources.models import (
    File,
    FileVersion,
    Paper,
    PaperFile,
    PaperVersion,
    StoredPdf,
)

INGEST_PAPERS_VERSION = 1
DOWNLOAD_PDFS_VERSION = 1
PDF_MIME_TYPE = "application/pdf"

# Retained in ``extras`` as references; new keys require a data-contract decision.
PAPER_EXTRAS_KEYS = (
    "keyword",
    "relatedPaper",
    "superordinatedPaper",
    "subordinatedPaper",
    "originatorPerson",
    "underDirectionOf",
    "originatorOrganization",
    "location",
    "consultation",
)
CONSULTATION_KEYS = (
    "id",
    "meeting",
    "agendaItem",
    "organization",
    "role",
    "authoritative",
)
FILE_EXTRAS_KEYS = ("meeting", "agendaItem", "masterFile", "derivativeFile")


# --- Step: ingest_papers ---------------------------------------------------


def ingest_papers(
    bvv: BVV,
    *,
    max_pages: int | None = None,
    newest_pages: int | None = None,
    modified_since: str | None = None,
    client: OParlClient | None = None,
) -> PipelineAttempt:
    """Enumerate the BVV's OParl papers and record new source versions.

    ``newest_pages`` reads only the last N list pages, newest first (ALLRIS
    lists are oldest first). Some servers reject ``modified_since`` (403).
    """
    if not bvv.api_url:
        raise ValueError(f"{bvv} has no OParl System endpoint.")
    client = client or OParlClient.for_bvv(bvv)
    with run_attempt(
        "sourcing.ingest_papers",
        INGEST_PAPERS_VERSION,
        bvv=bvv,
        inputs={"bvv": bvv.pk, "system_url": bvv.api_url},
        config={
            "max_pages": max_pages,
            "newest_pages": newest_pages,
            "modified_since": modified_since,
        },
    ) as run:
        system = client.get_json(bvv.api_url)
        params = {"modified_since": modified_since} if modified_since else None
        for body in client.iter_list(system["body"]):
            run.count("bodies")
            papers = (
                client.iter_pages_newest_first(body["paper"], newest_pages)
                if newest_pages
                else client.iter_list(body["paper"], params=params, max_pages=max_pages)
            )
            for raw in papers:
                run.count("selected")
                try:
                    with transaction.atomic():
                        outcome = record_paper(bvv, raw, run.attempt, client)
                except Exception as exc:
                    run.item_error(raw.get("id"), exc)
                else:
                    run.count(f"papers_{outcome}")
                run.tick()
    return run.attempt


def record_paper(
    bvv: BVV, raw: dict[str, Any], attempt: PipelineAttempt, client: OParlClient
) -> str:
    """Create a PaperVersion when the paper or its files changed. Returns the outcome."""
    linked: list[tuple[str, int, FileVersion]] = []
    if raw.get("mainFile"):
        linked.append(
            (PaperFile.Role.MAIN, 0, _record_file(raw["mainFile"], attempt, client))
        )
    for position, aux in enumerate(raw.get("auxiliaryFile") or []):
        linked.append(
            (PaperFile.Role.AUXILIARY, position, _record_file(aux, attempt, client))
        )

    fields = _paper_fields(raw)
    content_hash = _hash(
        {
            **fields,
            "files": [
                [role, pos, fv.file.oparl_id, fv.content_hash]
                for role, pos, fv in linked
            ],
        }
    )
    paper, _ = Paper.objects.get_or_create(oparl_id=raw["id"], defaults={"bvv": bvv})
    current = paper.current_version
    if current is not None and current.content_hash == content_hash:
        return "unchanged"

    version = PaperVersion.objects.create(
        paper=paper, attempt=attempt, content_hash=content_hash, **fields
    )
    PaperFile.objects.bulk_create(
        PaperFile(paper_version=version, file_version=fv, role=role, position=pos)
        for role, pos, fv in linked
    )
    paper.current_version = version
    paper.save(update_fields=["current_version"])
    return "new" if current is None else "changed"


def _record_file(
    raw: dict[str, Any] | str, attempt: PipelineAttempt, client: OParlClient
) -> FileVersion:
    if isinstance(raw, str):  # referenced instead of embedded
        raw = client.get_json(raw)
    fields = _file_fields(raw)
    content_hash = _hash(fields)
    file, _ = File.objects.get_or_create(oparl_id=raw["id"])
    current = file.current_version
    if current is not None and current.content_hash == content_hash:
        return current
    version = FileVersion.objects.create(
        file=file, attempt=attempt, content_hash=content_hash, **fields
    )
    file.current_version = version
    file.save(update_fields=["current_version"])
    return version


def _paper_fields(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "source_created": _datetime(raw.get("created")),
        "source_modified": _datetime(raw.get("modified")),
        "deleted": bool(raw.get("deleted", False)),
        "reference": raw.get("reference") or "",
        "name": raw.get("name") or "",
        "paper_type": raw.get("paperType") or "",
        "date": _date(raw.get("date")),
        "web_url": raw.get("web") or "",
        "extras": _paper_extras(raw),
    }


def _file_fields(raw: dict[str, Any]) -> dict[str, Any]:
    size = raw.get("size")
    return {
        "source_created": _datetime(raw.get("created")),
        "source_modified": _datetime(raw.get("modified")),
        "deleted": bool(raw.get("deleted", False)),
        "name": raw.get("name") or "",
        "file_name": raw.get("fileName") or "",
        "mime_type": raw.get("mimeType") or "",
        "date": _date(raw.get("date")),
        "size": size if isinstance(size, int) and size >= 0 else None,
        "source_checksum": raw.get("sha512Checksum") or raw.get("sha1Checksum") or "",
        "access_url": raw.get("accessUrl") or "",
        "download_url": raw.get("downloadUrl") or "",
        "extras": {
            key: _references(raw[key]) for key in FILE_EXTRAS_KEYS if raw.get(key)
        },
    }


def _paper_extras(raw: dict[str, Any]) -> dict[str, Any]:
    extras: dict[str, Any] = {}
    for key in PAPER_EXTRAS_KEYS:
        value = raw.get(key)
        if not value:
            continue
        if key == "consultation":
            extras[key] = [
                {k: _references(c[k]) for k in CONSULTATION_KEYS if k in c}
                if isinstance(c, dict)
                else c
                for c in value
            ]
        elif key == "keyword":
            extras[key] = value
        else:
            extras[key] = _references(value)
    return extras


def _references(value: Any) -> Any:
    """Reduce embedded OParl objects to their ``id`` URLs."""
    if isinstance(value, dict):
        return value.get("id")
    if isinstance(value, list):
        return [_references(item) for item in value]
    return value


def _datetime(value: Any):
    try:
        return parse_datetime(value) if isinstance(value, str) else None
    except ValueError:
        return None


def _date(value: Any):
    if not isinstance(value, str):
        return None
    try:
        return parse_date(value[:10])
    except ValueError:
        return None


def _hash(data: dict[str, Any]) -> str:
    encoded = json.dumps(data, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


# --- Step: download_pdfs ---------------------------------------------------


def download_pdfs(
    bvv: BVV,
    *,
    limit: int | None = None,
    newest: bool = False,
    client: OParlClient | None = None,
) -> PipelineAttempt:
    """Store the PDF bytes of current, not-yet-stored file versions of the BVV's papers.

    ``newest`` takes main files of the most recently created papers first.
    """
    client = client or OParlClient.for_bvv(bvv)
    with run_attempt(
        "sourcing.download_pdfs",
        DOWNLOAD_PDFS_VERSION,
        bvv=bvv,
        inputs={"bvv": bvv.pk},
        config={"limit": limit, "newest": newest},
    ) as run:
        files = (
            File.objects.filter(
                versions__paper_links__paper_version__paper__bvv=bvv,
                current_version__deleted=False,
                current_version__stored_pdf__isnull=True,
            )
            .filter(
                Q(current_version__mime_type=PDF_MIME_TYPE)
                | Q(current_version__mime_type="")
            )
            .select_related("current_version")
            .annotate(
                paper_created=Max(
                    "versions__paper_links__paper_version__source_created"
                ),
                is_main=Exists(
                    PaperFile.objects.filter(
                        file_version__file=OuterRef("pk"), role=PaperFile.Role.MAIN
                    )
                ),
            )
            .order_by(*(("-is_main", "-paper_created", "-pk") if newest else ("pk",)))
        )
        if limit:
            files = files[:limit]
        files = list(files)
        run.count("selected", len(files))
        for file in files:
            try:
                outcome = _download(file.current_version, client)
            except Exception as exc:
                run.item_error(file.oparl_id, exc)
            else:
                run.count(outcome)
            run.tick()
    return run.attempt


def _download(version: FileVersion, client: OParlClient) -> str:
    url = version.download_url or version.access_url
    if not url:
        return "no_url"
    content, content_type = client.download(url)
    if not version.mime_type and PDF_MIME_TYPE not in content_type.lower():
        return "not_pdf"
    if b"%PDF" not in content[:1024]:
        raise ValueError(f"Response is not a PDF (content-type {content_type!r}).")
    version.stored_pdf = store_pdf(content)
    version.save(update_fields=["stored_pdf"])
    return "downloaded"


def store_pdf(content: bytes) -> StoredPdf:
    """Store PDF bytes once per SHA-256 and return the blob record."""
    digest = hashlib.sha256(content).hexdigest()
    existing = StoredPdf.objects.filter(sha256=digest).first()
    if existing is not None:
        return existing
    relative_path = f"pdfs/{digest[:2]}/{digest}.pdf"
    path = settings.DATA_DIR / relative_path
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".part")
        temporary.write_bytes(content)
        temporary.replace(path)
    return StoredPdf.objects.create(
        sha256=digest, path=relative_path, size=len(content)
    )
