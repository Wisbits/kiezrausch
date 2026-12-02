import json

from django.contrib import admin
from django.utils.html import format_html

from kiezrausch.extractions.models import (
    DocumentText,
    ExtractionOutput,
    PlaceResolution,
    TopicAssignment,
)
from kiezrausch.readonly_admin import ReadOnlyAdmin


@admin.register(DocumentText)
class DocumentTextAdmin(ReadOnlyAdmin):
    list_display = ("stored_pdf", "extractor", "page_count", "created_at")


@admin.register(ExtractionOutput)
class ExtractionOutputAdmin(ReadOnlyAdmin):
    list_display = (
        "paper_version",
        "model",
        "prompt_version",
        "input_truncated",
        "created_at",
    )
    list_filter = ("model", "prompt_version")
    search_fields = ("paper_version__reference", "paper_version__name")
    exclude = ("output",)
    readonly_fields = ("formatted_output",)

    class Media:
        css = {"all": ("extractions/admin.css",)}

    @admin.display(description="Output")
    def formatted_output(self, obj: ExtractionOutput) -> str:
        pretty = json.dumps(obj.output, ensure_ascii=False, indent=2)
        return format_html('<pre class="extraction-output">{}</pre>', pretty)


@admin.register(PlaceResolution)
class PlaceResolutionAdmin(ReadOnlyAdmin):
    list_display = ("place_text", "status", "precision", "output", "created_at")
    list_filter = ("status", "precision")
    search_fields = ("place_text",)


@admin.register(TopicAssignment)
class TopicAssignmentAdmin(ReadOnlyAdmin):
    list_display = ("output", "topics", "model", "prompt_version", "created_at")
    list_filter = ("prompt_version",)
