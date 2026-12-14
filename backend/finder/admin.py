from django.contrib import admin
from .models import Candidate, Job


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "country", "status", "created_at")
    list_filter = ("status", "country")
    search_fields = ("title", "original_filename")


@admin.register(Candidate)
class CandidateAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "job", "match_percent", "marked", "created_at")
    list_filter = ("marked",)
    search_fields = ("name", "headline")
