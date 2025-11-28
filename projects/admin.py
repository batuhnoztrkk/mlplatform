from django.contrib import admin
from .models import Project


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "slug", "created_at")
    search_fields = ("name", "owner__username")
    readonly_fields = ("slug", "created_at", "updated_at")
