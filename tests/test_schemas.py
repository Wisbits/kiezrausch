"""The schema sent to the model must be self-contained and accept a valid reply."""

import json

from kiezrausch.extractions.schemas import PaperAnalysis, json_schema

VALID_PAPER_ANALYSIS = {
    "document_kind": "beschluss",
    "summary": "Kurz.",
    "originators": ["Fraktion X"],
    "stage": "decided",
    "relevance": {"score": 2, "reason": "Wenig spürbar."},
    "findings": [
        {
            "place_text": "Proskauer Straße",
            "place_kind": "street",
            "statement": "Tempo 30.",
            "evidence": {"quote": "Tempo 30 in der Proskauer Straße", "page": 1},
        }
    ],
}


def test_output_schema_has_no_unresolved_references():
    encoded = json.dumps(json_schema(PaperAnalysis))
    assert "$ref" not in encoded and "$defs" not in encoded


def test_reply_without_kind_fields_validates_with_defaults():
    analysis = PaperAnalysis.model_validate(VALID_PAPER_ANALYSIS)
    assert analysis.kind == "paper_analysis"
    assert analysis.findings[0].evidence.kind == "evidence"
