from django.contrib import admin
from .models import TaskGuide

@admin.register(TaskGuide)
class TaskGuideAdmin(admin.ModelAdmin):
    list_display = ('title', 'permission_required')
    search_fields = ('title', 'keywords', 'content')
