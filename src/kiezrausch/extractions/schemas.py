"""Pydantic models for structured model output (DRAFT, iterate with real papers).

Every object carries a ``kind`` discriminator so outputs map unambiguously to
domain types; the JSON schema sent to the model is generated from these models.
"""

from __future__ import annotations

import datetime as dt
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(_Model):
    kind: Literal["evidence"] = "evidence"
    quote: str = Field(description="Verbatim passage from the document.")
    page: int = Field(
        ge=1, description="Page number from the preceding '=== Seite N ===' marker."
    )


class DateMention(_Model):
    kind: Literal["date_mention"] = "date_mention"
    date_text: str = Field(description="The date exactly as written.")
    meaning: str = Field(
        description="What the date refers to, e.g. Baubeginn, Inkrafttreten."
    )


class PlaceFinding(_Model):
    kind: Literal["place_finding"] = "place_finding"
    place_text: str = Field(
        description="Place exactly as written; no district or city added."
    )
    place_kind: Literal[
        "address",
        "street",
        "street_section",
        "intersection",
        "park",
        "square",
        "building_or_site",
        "area",
        "other",
    ]
    statement: str = Field(
        description="Plain German: what is proposed, decided or reported about this place."
    )
    evidence: Evidence
    topic_label: str | None = Field(
        default=None,
        description="Tentative everyday-language topic, e.g. 'Sichere Kreuzungen'.",
    )
    dates: list[DateMention] = Field(default_factory=list)


class RelevanceEstimate(_Model):
    kind: Literal["relevance_estimate"] = "relevance_estimate"
    score: int = Field(
        ge=1,
        le=5,
        description=(
            "ESTIMATE, not a fact from the document: how noticeable this paper is in the "
            "daily life of an ordinary district resident (1 = barely, 5 = clearly)."
        ),
    )
    reason: str = Field(
        description="One plain-German sentence explaining the estimate."
    )


class DocumentDate(_Model):
    kind: Literal["document_date"] = "document_date"
    date: dt.date = Field(description="The date as ISO 8601 (YYYY-MM-DD).")
    date_text: str = Field(description="The date exactly as written.")
    evidence: Evidence


class ConsultationStep(_Model):
    kind: Literal["consultation_step"] = "consultation_step"
    date: dt.date = Field(description="Date of the session as ISO 8601 (YYYY-MM-DD).")
    body: str = Field(
        description="Committee or assembly exactly as written, e.g. 'BVV'."
    )
    session: str | None = Field(
        default=None,
        description="Session reference exactly as written, e.g. 'BVV-080/VI'.",
    )
    outcome: str | None = Field(
        default=None,
        description="Outcome (Erledigungsart) exactly as written; empty if none is given.",
    )
    page: int = Field(ge=1, description="Page number of the 'Beratungsfolge' table.")


class PaperReference(_Model):
    kind: Literal["paper_reference"] = "paper_reference"
    reference: str = Field(
        description="Another Drucksache's number exactly as written, e.g. 'DRS/1320/V'."
    )
    evidence: Evidence


class PaperAnalysis(_Model):
    kind: Literal["paper_analysis"] = "paper_analysis"
    document_kind: Literal[
        "antrag",
        "beschluss",
        "beschlussempfehlung",
        "vorlage_zur_kenntnisnahme",
        "vorlage_zur_beschlussfassung",
        "grosse_anfrage",
        "kleine_anfrage",
        "muendliche_anfrage",
        "einwohneranfrage",
        "resolution",
        "mitteilung",
        "bebauungsplan",
        "other",
    ]
    document_date: DocumentDate | None = Field(
        default=None,
        description=(
            "The document's own date: the closing line '<Bezirk>, den <Datum>' if "
            "present, otherwise a date the document states as its own. Null if none."
        ),
    )
    consultations: list[ConsultationStep] = Field(
        default_factory=list,
        description="One entry per row of the 'Beratungsfolge' table, in source order.",
    )
    referenced_papers: list[PaperReference] = Field(
        default_factory=list,
        description=(
            "Other Drucksachen the text names by number, once each; not this "
            "paper's own number."
        ),
    )
    summary: str = Field(description="At most three plain-German sentences.")
    originators: list[str] = Field(
        description="Submitters exactly as named (parties, committees, office)."
    )
    stage: Literal[
        "proposed", "decided", "rejected", "report", "question", "answer", "unknown"
    ]
    relevance: RelevanceEstimate
    findings: list[PlaceFinding] = Field(
        description="One entry per place the paper concerns; empty if none."
    )


def json_schema(model: type[BaseModel]) -> dict[str, Any]:
    """Return the model's JSON schema with ``$ref``s inlined for tool input."""
    schema = model.model_json_schema()
    definitions = schema.pop("$defs", {})

    def resolve(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return resolve(definitions[node["$ref"].rsplit("/", 1)[-1]])
            return {
                key: resolve(value) for key, value in node.items() if key != "title"
            }
        if isinstance(node, list):
            return [resolve(item) for item in node]
        return node

    return resolve(schema)
