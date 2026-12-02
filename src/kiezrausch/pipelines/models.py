"""Processing history shared by every pipeline step."""

from django.db import models


class PipelineAttempt(models.Model):
    """One execution of a named step: its inputs, configuration and outcome.

    Records produced by a step point back to the attempt that created them, so
    reruns add new outputs instead of overwriting earlier ones.
    """

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        PARTIAL = "partial", "Succeeded with item errors"
        FAILED = "failed", "Failed"

    step = models.CharField(max_length=100)
    step_version = models.PositiveIntegerField()
    bvv = models.ForeignKey(
        "bvvs.BVV",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="pipeline_attempts",
    )
    inputs = models.JSONField(default=dict, blank=True)
    config = models.JSONField(default=dict, blank=True)
    code_version = models.CharField(max_length=60, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.RUNNING
    )
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    stats = models.JSONField(default=dict, blank=True)
    item_errors = models.JSONField(default=list, blank=True)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["step", "-started_at"])]

    def __str__(self) -> str:
        return f"#{self.pk} {self.step} v{self.step_version} ({self.status})"
