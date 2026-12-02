"""Machine outputs of the extraction steps, and their human reviews.

The extraction models hold what the pipeline produced. ``OutputReview`` stores a
human verdict apart from the output it judges; the pipeline never writes one.
"""

from django.conf import settings
from django.db import models


class DocumentText(models.Model):
    """Text of a stored PDF with ``=== Seite N ===`` page markers."""

    stored_pdf = models.ForeignKey(
        "sources.StoredPdf", on_delete=models.PROTECT, related_name="texts"
    )
    attempt = models.ForeignKey(
        "pipelines.PipelineAttempt",
        on_delete=models.PROTECT,
        related_name="document_texts",
    )
    extractor = models.CharField(max_length=100)
    page_count = models.PositiveIntegerField()
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.stored_pdf} via {self.extractor}"


class ExtractionOutput(models.Model):
    """Structured model output for one paper version, as returned by the model."""

    paper_version = models.ForeignKey(
        "sources.PaperVersion",
        on_delete=models.PROTECT,
        related_name="extraction_outputs",
    )
    attempt = models.ForeignKey(
        "pipelines.PipelineAttempt",
        on_delete=models.PROTECT,
        related_name="extraction_outputs",
    )
    input_texts = models.ManyToManyField(
        DocumentText, related_name="extraction_outputs"
    )
    provider = models.CharField(max_length=50)
    model = models.CharField(max_length=100)
    prompt_version = models.CharField(max_length=50)
    input_truncated = models.BooleanField(default=False)
    input_hash = models.CharField(
        max_length=64,
        blank=True,
        help_text="SHA-256 of the system text, user text and output schema.",
    )
    reused_from = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="reuses",
        help_text="Set when no model call was made: the input was identical.",
    )
    output = models.JSONField()
    usage = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["paper_version", "model", "prompt_version"])]

    def __str__(self) -> str:
        return f"{self.paper_version} · {self.model} · {self.prompt_version}"


class OutputReview(models.Model):
    """A reviewer's verdict on one machine output. Append-only: the latest wins.

    This judges the machine output only; it does not publish anything.
    """

    class Decision(models.TextChoices):
        ACCEPT = "accept", "Accept"
        REJECT = "reject", "Reject"
        NEEDS_CORRECTION = "needs_correction", "Needs correction"

    output = models.ForeignKey(
        ExtractionOutput, on_delete=models.PROTECT, related_name="reviews"
    )
    decision = models.CharField(max_length=20, choices=Decision.choices)
    reason = models.TextField(blank=True)
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(decision="accept") | ~models.Q(reason=""),
                name="review_reason_required_unless_accept",
            )
        ]

    def __str__(self) -> str:
        return f"{self.output_id} · {self.decision}"


class PlaceResolution(models.Model):
    """Where one place finding of an output is located (its coordinates). Append-only.

    The latest row per ``(output, finding_index)`` wins. The original wording,
    the query, all candidates and the chosen point's precision stay visible.
    """

    class Status(models.TextChoices):
        RESOLVED = "resolved", "Resolved"
        AMBIGUOUS = "ambiguous", "Ambiguous"
        UNRESOLVED = "unresolved", "Unresolved"

    output = models.ForeignKey(
        ExtractionOutput, on_delete=models.PROTECT, related_name="place_resolutions"
    )
    finding_index = models.PositiveIntegerField()
    attempt = models.ForeignKey(
        "pipelines.PipelineAttempt",
        on_delete=models.PROTECT,
        related_name="place_resolutions",
    )
    place_text = models.CharField(max_length=500)
    query = models.CharField(max_length=600)
    status = models.CharField(max_length=20, choices=Status.choices)
    precision = models.CharField(
        max_length=20, blank=True, help_text="address, street or place."
    )
    lat = models.FloatField(null=True, blank=True)
    lon = models.FloatField(null=True, blank=True)
    candidates = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]
        indexes = [models.Index(fields=["output", "finding_index"])]

    def __str__(self) -> str:
        return f"{self.place_text} · {self.status}"


class TopicAssignment(models.Model):
    """Everyday-language topics for one output, picked from a fixed list. Append-only.

    The latest row per output wins. Topics are navigation aids, provisional by
    design; they never replace the source wording kept in the output.
    """

    output = models.ForeignKey(
        ExtractionOutput, on_delete=models.PROTECT, related_name="topic_assignments"
    )
    attempt = models.ForeignKey(
        "pipelines.PipelineAttempt",
        on_delete=models.PROTECT,
        related_name="topic_assignments",
    )
    provider = models.CharField(max_length=50)
    model = models.CharField(max_length=100)
    prompt_version = models.CharField(max_length=50)
    topics = models.JSONField(default=list)
    usage = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]

    def __str__(self) -> str:
        return f"{self.output_id} · {', '.join(self.topics)}"
