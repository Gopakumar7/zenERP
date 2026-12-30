from django.contrib import admin
from .models import LearningCategory, LearningVideo, LearningProgress, LearningQuestion, LearningComment, LearningRating

@admin.register(LearningCategory)
class LearningCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'display_order', 'active', 'tenant')
    list_filter = ('active', 'tenant')
    search_fields = ('name', 'description')


@admin.register(LearningVideo)
class LearningVideoAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'display_order', 'active', 'duration_seconds', 'tenant')
    list_filter = ('category', 'active', 'tenant')
    search_fields = ('title', 'description')
    prepopulated_fields = {'slug': ('title',)}


@admin.register(LearningProgress)
class LearningProgressAdmin(admin.ModelAdmin):
    list_display = ('user', 'video', 'completion_percentage', 'last_position_seconds', 'last_watched_date')
    list_filter = ('video__category', 'last_watched_date')
    search_fields = ('user__username', 'video__title')


@admin.register(LearningQuestion)
class LearningQuestionAdmin(admin.ModelAdmin):
    list_display = ('video', 'user', 'question_date', 'has_answer')
    list_filter = ('question_date',)
    search_fields = ('user__username', 'video__title', 'question', 'answer')

    def has_answer(self, obj):
        return bool(obj.answer)
    has_answer.boolean = True


@admin.register(LearningComment)
class LearningCommentAdmin(admin.ModelAdmin):
    list_display = ('video', 'user', 'created_date', 'is_reply')
    list_filter = ('created_date',)
    search_fields = ('user__username', 'video__title', 'comment')

    def is_reply(self, obj):
        return bool(obj.parent_comment)
    is_reply.boolean = True


@admin.register(LearningRating)
class LearningRatingAdmin(admin.ModelAdmin):
    list_display = ('video', 'user', 'rating', 'created_date')
    list_filter = ('rating', 'created_date')
    search_fields = ('user__username', 'video__title')
