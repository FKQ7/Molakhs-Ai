from django.contrib import admin
from .models import UploadedFile, Summary, SummarySection


@admin.register(UploadedFile)
class UploadedFileAdmin(admin.ModelAdmin):
    list_display = ['original_filename', 'file_type', 'file_size', 'user', 'processing_status', 'uploaded_at']
    list_filter = ['file_type', 'processing_status', 'uploaded_at']
    search_fields = ['original_filename', 'user__username']
    readonly_fields = ['uploaded_at']


@admin.register(Summary)
class SummaryAdmin(admin.ModelAdmin):
    list_display = ['uploaded_file', 'language', 'created_at']
    list_filter = ['language', 'created_at']
    search_fields = ['uploaded_file__original_filename']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(SummarySection)
class SummarySectionAdmin(admin.ModelAdmin):
    list_display = ['title', 'summary', 'language', 'order']
    list_filter = ['language', 'summary']
    search_fields = ['title', 'content']
