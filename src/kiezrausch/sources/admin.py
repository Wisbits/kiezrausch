from django.contrib import admin

from kiezrausch.readonly_admin import ReadOnlyAdmin, ReadOnlyInline
from kiezrausch.sources.models import (
    File,
    FileVersion,
    Paper,
    PaperFile,
    PaperVersion,
    StoredPdf,
)


class PaperVersionInline(ReadOnlyInline):
    model = PaperVersion
    fields = (
        "recorded_at",
        "reference",
        "name",
        "paper_type",
        "date",
        "deleted",
        "attempt",
    )
    readonly_fields = fields


class PaperFileInline(ReadOnlyInline):
    model = PaperFile
    fields = ("role", "position", "file_version")
    readonly_fields = fields


class FileVersionInline(ReadOnlyInline):
    model = FileVersion
    fields = ("recorded_at", "name", "mime_type", "deleted", "stored_pdf", "attempt")
    readonly_fields = fields


@admin.register(Paper)
class PaperAdmin(ReadOnlyAdmin):
    list_display = ("__str__", "bvv", "first_seen_at")
    list_filter = ("bvv",)
    search_fields = ("oparl_id", "versions__reference", "versions__name")
    inlines = [PaperVersionInline]


@admin.register(PaperVersion)
class PaperVersionAdmin(ReadOnlyAdmin):
    list_display = ("reference", "name", "paper_type", "date", "deleted", "recorded_at")
    search_fields = ("reference", "name")
    inlines = [PaperFileInline]


@admin.register(File)
class FileAdmin(ReadOnlyAdmin):
    list_display = ("__str__", "first_seen_at")
    search_fields = ("oparl_id", "versions__name", "versions__file_name")
    inlines = [FileVersionInline]


@admin.register(FileVersion)
class FileVersionAdmin(ReadOnlyAdmin):
    list_display = ("__str__", "mime_type", "deleted", "stored_pdf", "recorded_at")


@admin.register(StoredPdf)
class StoredPdfAdmin(ReadOnlyAdmin):
    list_display = ("sha256", "size", "path", "created_at")
    search_fields = ("sha256",)
