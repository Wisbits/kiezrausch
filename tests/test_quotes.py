"""Quote check: quirks seen in stored ALLRIS texts must not cause false mismatches."""

import pytest

from kiezrausch.extractions import quotes
from kiezrausch.extractions.quotes import check_output, check_quote, split_pages

TEXT = (
    "=== Seite 1 ===\n"
    "Die Steue-\nrung der Bezirksverordneten-\nversammlung erfolgt „Parkanlage“ – bis 2027.\n"
    "Förderung für Nachwuchs-\nKünstler.\n\n"
    "=== Seite 2 ===\n"
    "Das Grundstück mit dem Finanzamt wird\nverkauft.\n"
)

# quote, cited page, expected (outcome, page found)
CASES = {
    "line-end hyphenation": (
        "Steuerung der Bezirksverordnetenversammlung",
        1,
        ("matched", 1),
    ),
    "compound hyphen kept by the model": ("Nachwuchs-Künstler", 1, ("matched", 1)),
    "typographic quotes and dashes": ('"Parkanlage" - bis 2027', 1, ("matched", 1)),
    "line breaks as spaces": ("Finanzamt wird verkauft", 2, ("matched", 2)),
    "wrong page cited": ("Finanzamt wird verkauft", 1, ("other_page", 2)),
    "paraphrase": ("Das Grundstück mit dem Dienstgebäude", 2, ("not_found", None)),
    "empty quote": ("  ", 1, ("not_found", None)),
}


@pytest.mark.parametrize("name", CASES)
def test_check_quote(name):
    quote, page, expected = CASES[name]
    assert check_quote(quote, page, split_pages(TEXT)) == expected


def test_check_output_covers_findings_document_date_and_references():
    evidence = {"quote": "Finanzamt wird verkauft", "page": 2}
    data = {
        "findings": [{"evidence": evidence}],
        "document_date": {"evidence": {**evidence, "page": 1}},
        "referenced_papers": [{"evidence": {"quote": "erfunden", "page": 1}}],
    }

    outcomes = {c["label"]: c["outcome"] for c in check_output(data, TEXT)}

    assert outcomes == {
        "findings[0]": "matched",
        "document_date": "other_page",
        "referenced_papers[0]": "not_found",
    }


def test_passage_finds_the_quote_across_hyphenation_and_breaks():
    text = "=== Seite 1 ===\nAnfang.\n\n=== Seite 2 ===\nVor Ort soll die Steue-\nrung der Ampel  geändert werden. Ende."
    found = quotes.passage("Steuerung der Ampel", 2, text, width=8)

    assert found == {
        "before": "oll die ",
        "quote": "Steue-\nrung der Ampel",
        "after": "  geände",
    }
    assert quotes.passage("Steuerung der Ampel", 1, text) is None
    assert quotes.passage("nicht vorhanden", 2, text) is None
