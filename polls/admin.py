from django.contrib import admin
from .models import (
    PollConfig,
    PollQuestion,
    PollResponse,
    PollAnswer,
)


class PollQuestionInline(admin.TabularInline):
    model = PollQuestion
    extra = 0
    fields = [
        "order",
        "column_name",
        "field_type",
        "number_subtype",
        "title",
        "description",
        "min_value",
        "max_value",
        "step",
        "options",
        "is_required",
    ]
    readonly_fields = []
    show_change_link = True


@admin.register(PollConfig)
class PollConfigAdmin(admin.ModelAdmin):
    list_display = [
        "project",
        "title",
        "is_active",
        "public_slug",
        "created_at",
    ]
    search_fields = ["title", "project__name", "public_slug"]
    list_filter = ["is_active", "created_at"]
    inlines = [PollQuestionInline]
    ordering = ["-created_at"]


class PollAnswerInline(admin.TabularInline):
    model = PollAnswer
    extra = 0
    fields = [
        "question",
        "raw_value",
        "numeric_value",
    ]
    readonly_fields = ["question", "raw_value", "numeric_value"]
    can_delete = False


@admin.register(PollResponse)
class PollResponseAdmin(admin.ModelAdmin):
    list_display = [
        "poll",
        "id",
        "client_ip",
        "created_at",
        "predicted_label",
        "predicted_proba",
    ]
    search_fields = ["client_ip", "user_agent", "id"]
    list_filter = ["created_at"]
    readonly_fields = [
        "created_at",
        "predicted_label",
        "predicted_proba",
    ]
    inlines = [PollAnswerInline]
    ordering = ["-created_at"]


@admin.register(PollQuestion)
class PollQuestionAdmin(admin.ModelAdmin):
    list_display = [
        "poll",
        "order",
        "title",
        "field_type",
        "column_name",
    ]
    search_fields = [
        "title",
        "column_name",
        "poll__title",
        "poll__project__name",
    ]
    list_filter = ["field_type", "number_subtype"]
    ordering = ["poll", "order"]


@admin.register(PollAnswer)
class PollAnswerAdmin(admin.ModelAdmin):
    list_display = [
        "response",
        "question",
        "raw_value",
        "numeric_value",
    ]
    search_fields = ["raw_value", "question__title"]
    list_filter = ["question__field_type"]
    readonly_fields = [
        "response",
        "question",
        "raw_value",
        "numeric_value",
    ]
