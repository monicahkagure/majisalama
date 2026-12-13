from django.contrib import admin

from .models import Assignment, ReportPhoto, ReportUpdate, WaterSourceReport


class ReportPhotoInline(admin.TabularInline):
    model = ReportPhoto
    extra = 0


class ReportUpdateInline(admin.TabularInline):
    model = ReportUpdate
    extra = 0


class AssignmentInline(admin.TabularInline):
    model = Assignment
    extra = 0


@admin.register(WaterSourceReport)
class WaterSourceReportAdmin(admin.ModelAdmin):
    list_display = (
        "tracking_code", "source_type", "county", "ward", "status", "priority",
        "illness_reported", "is_sample", "created_at",
    )
    list_filter = ("status", "priority", "source_type", "county", "illness_reported", "is_sample", "is_anonymous")
    search_fields = ("tracking_code", "county", "sub_county", "ward", "village", "description", "reporter_name")
    readonly_fields = ("tracking_code", "created_at", "updated_at")
    inlines = [ReportPhotoInline, ReportUpdateInline, AssignmentInline]


@admin.register(ReportUpdate)
class ReportUpdateAdmin(admin.ModelAdmin):
    list_display = ("report", "author", "new_status", "is_public", "created_at")
    list_filter = ("is_public", "new_status")
    search_fields = ("report__tracking_code", "note")


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ("report", "assigned_to", "assignee_name", "due_date")
    list_filter = ("due_date",)
    search_fields = ("report__tracking_code", "assignee_name")


@admin.register(ReportPhoto)
class ReportPhotoAdmin(admin.ModelAdmin):
    list_display = ("report", "uploaded_at")
    search_fields = ("report__tracking_code",)
