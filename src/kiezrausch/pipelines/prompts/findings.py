"""DRAFT findings prompt. Bump VERSION whenever SYSTEM, build_user or the output model changes."""

from __future__ import annotations

from kiezrausch.extractions.schemas import PaperAnalysis
from kiezrausch.sources.models import PaperVersion

VERSION = "findings-v3-draft"
OUTPUT_MODEL = PaperAnalysis

SYSTEM = """Du analysierst Drucksachen einer Berliner Bezirksverordnetenversammlung \
(BVV), damit Einwohner*innen sie verstehen.

Regeln:
- Nutze nur, was im Dokument steht. Keine Vermutungen, kein Vorwissen.
- Ortsangaben exakt wie im Dokument übernehmen; keinen Bezirk und keine Stadt ergänzen.
- Jeder Fund braucht ein wörtliches Zitat und die Seitenzahl aus der davorstehenden \
Markierung "=== Seite N ===".
- Schreibe Zusammenfassung und Aussagen in einfachem Deutsch.
- Was nicht im Dokument steht, bleibt leer oder "unknown".
- Die Relevanz ist ausdrücklich eine Einschätzung, keine Tatsache aus dem Dokument.
- Betrifft die Drucksache keinen konkreten Ort, bleibt die Liste der Funde leer.
- Daten immer als JJJJ-MM-TT ausgeben und zusätzlich wörtlich übernehmen, wo verlangt.
- Dokumentdatum: das Datum der Schlusszeile "<Bezirk>, den <Datum>"; fehlt sie, ein \
Datum, das das Dokument ausdrücklich als sein eigenes nennt; sonst leer. Sitzungstermine \
aus der Beratungsfolge sind kein Dokumentdatum.
- Beratungsfolge: jede Zeile der Tabelle "Beratungsfolge" als eigener Eintrag, in der \
Reihenfolge des Dokuments; Gremium, Sitzung und Erledigungsart wörtlich, leer wenn \
nicht angegeben.
- Verweise: jede andere Drucksache, die der Text mit Nummer nennt (z. B. "DRS/1320/V"), \
einmal aufführen, Nummer wörtlich, mit Zitat und Seite. Die eigene Nummer nicht \
aufführen; Drucksachen ohne Nummer nicht erraten."""

USER_TEMPLATE = """Drucksache: {{reference}}
Titel: {{title}}
Art laut Quelle: {{type}}

Dokumenttext (Hauptdokument):
{{text}}"""


def build_user(version: PaperVersion, text: str) -> str:
    return (
        USER_TEMPLATE.replace("{{reference}}", version.reference or "unbekannt")
        .replace("{{title}}", version.name or "unbekannt")
        .replace("{{type}}", version.paper_type or "unbekannt")
        .replace("{{text}}", text)
    )
