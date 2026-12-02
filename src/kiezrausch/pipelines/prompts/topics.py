"""DRAFT topic prompt: one or two everyday topics per paper, from a fixed list.

Bump VERSION whenever TOPICS, SYSTEM or build_user changes.
"""

from __future__ import annotations

from typing import Any, Literal

from django.conf import settings
from pydantic import BaseModel, ConfigDict, Field

VERSION = "topics-v1-draft"

TOPICS = tuple(settings.CONFIG.topics.names)  # [topics] in config.toml

Topic = Literal[TOPICS]  # type: ignore[valid-type]


class TopicChoice(BaseModel):
    """Record the topics of one district assembly paper."""

    model_config = ConfigDict(extra="forbid")

    topics: list[Topic] = Field(
        min_length=1,
        max_length=2,
        description="The main topic first; a second only if it adds a useful way to find the paper.",
    )


OUTPUT_MODEL = TopicChoice

SYSTEM = """Du ordnest Drucksachen einer Berliner Bezirksverordnetenversammlung \
Themen zu, damit Einwohner*innen sie finden.

Regeln:
- Wähle genau ein Hauptthema aus der Liste, ein zweites nur, wenn es einen \
zusätzlichen Weg zum Finden eröffnet.
- Entscheide nur nach Titel, Zusammenfassung und Aussagen unten. Keine Vermutungen.
- Passt nichts, wähle "Sonstiges"."""


def build_user(title: str, data: dict[str, Any]) -> str:
    places = "\n".join(
        f"- {f['place_text']}: {f['statement']}" for f in data.get("findings", [])
    )
    return (
        f"Titel: {title.strip() or 'unbekannt'}\n"
        f"Zusammenfassung: {data.get('summary', '')}\n"
        f"Orte und Aussagen:\n{places or '(keine)'}"
    )
