"""Django Admin registration for BVV records."""

from django.contrib import admin

from kiezrausch.bvvs.models import BVV


@admin.register(BVV)
class BVVAdmin(admin.ModelAdmin):
    list_display = ("name", "website_url", "api_url")
    search_fields = ("name",)
