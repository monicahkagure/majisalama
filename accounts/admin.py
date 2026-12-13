from django.contrib import admin

from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "phone", "county", "sub_county")
    list_filter = ("county",)
    search_fields = ("user__username", "user__email", "phone")
