"""Persisted Berlin district assembly records."""

from django.db import models


class BVV(models.Model):
    name = models.CharField(max_length=255, unique=True)
    website_url = models.URLField()
    api_url = models.URLField(blank=True)

    class Meta:
        verbose_name = "BVV"
        verbose_name_plural = "BVVs"

    def __str__(self) -> str:
        return self.name
