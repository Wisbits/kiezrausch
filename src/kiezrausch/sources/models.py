"""OParl-derived source records: stable identities and immutable source versions.

Identity records (Paper, File) only point to their current version. Values
supplied by OParl live on version records, which are never updated, so upstream
changes and deletions never overwrite earlier source state.
"""

from django.db import models

URL_MAX_LENGTH = 1000


class StoredPdf(models.Model):
    """A locally stored PDF, addressed by the SHA-256 of its content."""

    sha256 = models.CharField(max_length=64, unique=True)
    path = models.CharField(max_length=255, help_text="Relative to DATA_DIR.")
    size = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "stored PDF"

    def __str__(self) -> str:
        return self.sha256[:12]


class Paper(models.Model):
    """Stable identity of an OParl Paper (Drucksache)."""

    bvv = models.ForeignKey("bvvs.BVV", on_delete=models.PROTECT, related_name="papers")
    oparl_id = models.URLField(max_length=URL_MAX_LENGTH, unique=True)
    current_version = models.ForeignKey(
        "PaperVersion",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    first_seen_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        version = self.current_version
        if version is None:
            return self.oparl_id
        return f"{version.reference} {version.name}".strip()[:120]


class PaperVersion(models.Model):
    """Source state of a Paper as observed by one ingestion attempt."""

    paper = models.ForeignKey(Paper, on_delete=models.PROTECT, related_name="versions")
    attempt = models.ForeignKey(
        "pipelines.PipelineAttempt",
        on_delete=models.PROTECT,
        related_name="paper_versions",
    )
    content_hash = models.CharField(max_length=64)
    source_created = models.DateTimeField(null=True, blank=True)
    source_modified = models.DateTimeField(null=True, blank=True)
    deleted = models.BooleanField(default=False)
    reference = models.CharField(max_length=255, blank=True)
    name = models.TextField(blank=True)
    paper_type = models.CharField(max_length=255, blank=True)
    date = models.DateField(null=True, blank=True)
    web_url = models.URLField(max_length=URL_MAX_LENGTH, blank=True)
    extras = models.JSONField(default=dict, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]

    def __str__(self) -> str:
        return f"{self.reference or self.paper.oparl_id} (v#{self.pk})"


class File(models.Model):
    """Stable identity of an OParl File."""

    oparl_id = models.URLField(max_length=URL_MAX_LENGTH, unique=True)
    current_version = models.ForeignKey(
        "FileVersion", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    first_seen_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        version = self.current_version
        return (version.name or version.file_name) if version else self.oparl_id


class FileVersion(models.Model):
    """Source state of a File as observed by one ingestion attempt.

    ``stored_pdf`` is the only field set after creation: once, when the
    download step stores the bytes.
    """

    file = models.ForeignKey(File, on_delete=models.PROTECT, related_name="versions")
    attempt = models.ForeignKey(
        "pipelines.PipelineAttempt",
        on_delete=models.PROTECT,
        related_name="file_versions",
    )
    content_hash = models.CharField(max_length=64)
    source_created = models.DateTimeField(null=True, blank=True)
    source_modified = models.DateTimeField(null=True, blank=True)
    deleted = models.BooleanField(default=False)
    name = models.TextField(blank=True)
    file_name = models.CharField(max_length=255, blank=True)
    mime_type = models.CharField(max_length=100, blank=True)
    date = models.DateField(null=True, blank=True)
    size = models.PositiveBigIntegerField(null=True, blank=True)
    source_checksum = models.CharField(max_length=128, blank=True)
    access_url = models.URLField(max_length=URL_MAX_LENGTH, blank=True)
    download_url = models.URLField(max_length=URL_MAX_LENGTH, blank=True)
    stored_pdf = models.ForeignKey(
        StoredPdf,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="file_versions",
    )
    extras = models.JSONField(default=dict, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]

    def __str__(self) -> str:
        return f"{self.name or self.file_name or self.file.oparl_id} (v#{self.pk})"


class PaperFile(models.Model):
    """A File version attached to a Paper version, in its source role."""

    class Role(models.TextChoices):
        MAIN = "main", "Main file"
        AUXILIARY = "auxiliary", "Auxiliary file"

    paper_version = models.ForeignKey(
        PaperVersion, on_delete=models.PROTECT, related_name="file_links"
    )
    file_version = models.ForeignKey(
        FileVersion, on_delete=models.PROTECT, related_name="paper_links"
    )
    role = models.CharField(max_length=20, choices=Role.choices)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["role", "position"]
        constraints = [
            models.UniqueConstraint(
                fields=["paper_version", "role", "position"],
                name="unique_paper_file_slot",
            )
        ]
