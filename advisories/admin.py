from django.contrib import admin

from .models import Advisory


@admin.register(Advisory)
class AdvisoryAdmin(admin.ModelAdmin):
    list_display = ("title", "severity", "county", "valid_from", "valid_until", "is_published")
    list_filter = ("severity", "is_published", "county")
    search_fields = ("title", "body")
