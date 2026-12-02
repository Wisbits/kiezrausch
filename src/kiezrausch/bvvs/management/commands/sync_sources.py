"""Load the councils in config.toml into the database: ``manage.py sync_sources``.

Creates missing councils and updates their URLs. It never deletes: stored papers
and their versions refer to these rows and are immutable. Whether a council may
be processed is decided by ``enabled`` in config.toml, not by this command.
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand

from kiezrausch.bvvs.models import BVV


class Command(BaseCommand):
    help = "Create or update the councils listed under [[sources]] in config.toml."

    def handle(self, *args: Any, **options: Any) -> None:
        counts = {"created": 0, "updated": 0, "unchanged": 0}
        for source in settings.SOURCES:
            fields = {
                "website_url": source.website_url,
                "api_url": source.api_url,
            }
            bvv, created = BVV.objects.get_or_create(name=source.name, defaults=fields)
            if created:
                counts["created"] += 1
            elif any(getattr(bvv, key) != value for key, value in fields.items()):
                for key, value in fields.items():
                    setattr(bvv, key, value)
                bvv.save(update_fields=list(fields))
                counts["updated"] += 1
            else:
                counts["unchanged"] += 1
        self.stdout.write(
            f"Sources: {counts['created']} created, {counts['updated']} updated, "
            f"{counts['unchanged']} unchanged."
        )
