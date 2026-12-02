"""Deterministic check that a model's quotes appear on the pages they cite.

Computed whenever outputs are read; nothing is stored. Comparison keeps only
letters and digits (after Unicode NFKC), so line-end hyphenation, line breaks,
typographic quotes and dashes cannot cause a mismatch. A quote that differs
from the page only in punctuation therefore still counts as found.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

PAGE_MARKER = re.compile(r"=== Seite (\d+) ===")
NOT_WORD = re.compile(r"\W+")

MATCHED, OTHER_PAGE, NOT_FOUND = "matched", "other_page", "not_found"


def _squash(text: str) -> str:
    return NOT_WORD.sub("", unicodedata.normalize("NFKC", text)).replace("_", "")


def split_pages(text: str) -> dict[int, str]:
    """Map page number to squashed page text, from the ``=== Seite N ===`` markers."""
    parts = PAGE_MARKER.split(text)
    return {int(n): _squash(body) for n, body in zip(parts[1::2], parts[2::2])}


def check_quote(quote: str, page: int, pages: dict[int, str]) -> tuple[str, int | None]:
    """Return ``(outcome, page_found)``; ``page_found`` is set for other_page."""
    needle = _squash(quote)
    if not needle:
        return NOT_FOUND, None
    if needle in pages.get(page, ""):
        return MATCHED, page
    for number, body in pages.items():
        if needle in body:
            return OTHER_PAGE, number
    return NOT_FOUND, None


def check_output(data: dict[str, Any], text: str) -> list[dict[str, Any]]:
    """Check every ``evidence`` of a paper analysis against the input text."""
    pages = split_pages(text)
    checks = []
    for label, evidence in _evidences(data):
        if not isinstance(evidence, dict) or not isinstance(evidence.get("page"), int):
            continue
        outcome, found = check_quote(
            str(evidence.get("quote", "")), evidence["page"], pages
        )
        checks.append(
            {
                "label": label,
                "quote": evidence.get("quote", ""),
                "page": evidence["page"],
                "outcome": outcome,
                "found_page": found,
            }
        )
    return checks


def _evidences(data: dict[str, Any]):
    for i, finding in enumerate(data.get("findings") or []):
        if isinstance(finding, dict):
            yield f"findings[{i}]", finding.get("evidence")
    if isinstance(data.get("document_date"), dict):
        yield "document_date", data["document_date"].get("evidence")
    for i, ref in enumerate(data.get("referenced_papers") or []):
        if isinstance(ref, dict):
            yield f"referenced_papers[{i}]", ref.get("evidence")


def passage(
    quote: str, page: int, text: str, width: int = 280
) -> dict[str, str] | None:
    """The quote in its page, with surrounding text, for display; None if not found.

    Matching is as lenient as the check: only letters and digits count, so
    hyphenation and line breaks between them are skipped.
    """
    parts = PAGE_MARKER.split(text)
    body = dict(zip((int(n) for n in parts[1::2]), parts[2::2])).get(page)
    letters = list(_squash(quote))
    if body is None or not letters:
        return None
    body = unicodedata.normalize("NFKC", body)
    found = re.search("[\\W_]*".join(map(re.escape, letters)), body)
    if not found:
        return None
    start, end = found.span()
    return {
        "before": body[max(0, start - width) : start],
        "quote": body[start:end],
        "after": body[end : end + width],
    }
