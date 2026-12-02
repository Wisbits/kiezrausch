from django.contrib import admin

from kiezrausch.pipelines.models import PipelineAttempt
from kiezrausch.readonly_admin import ReadOnlyAdmin


@admin.register(PipelineAttempt)
class PipelineAttemptAdmin(ReadOnlyAdmin):
    list_display = (
        "id",
        "step",
        "step_version",
        "bvv",
        "status",
        "started_at",
        "finished_at",
        "stats",
    )
    list_filter = ("step", "status", "bvv")
