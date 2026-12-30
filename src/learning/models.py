from django.db import models
from django.conf import settings
from core.models import TenantModel

class LearningCategory(TenantModel):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    display_order = models.IntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        db_table = 'learning_category'
        verbose_name = 'Learning Category'
        verbose_name_plural = 'Learning Categories'
        ordering = ['display_order', 'name']

    def __str__(self):
        return self.name


class LearningVideo(TenantModel):
    category = models.ForeignKey(LearningCategory, on_delete=models.CASCADE, related_name='videos')
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    thumbnail_url = models.URLField(max_length=500, blank=True)
    video_url = models.URLField(max_length=500)  # S3 bucket URL
    duration_seconds = models.IntegerField(default=0)
    display_order = models.IntegerField(default=0)
    active = models.BooleanField(default=True)
    created_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'learning_video'
        verbose_name = 'Learning Video'
        verbose_name_plural = 'Learning Videos'
        ordering = ['display_order', 'title']

    def __str__(self):
        return f"{self.category.name} - {self.title}"


class LearningProgress(TenantModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    video = models.ForeignKey(LearningVideo, on_delete=models.CASCADE, related_name='progress_records')
    last_position_seconds = models.IntegerField(default=0)
    completion_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    total_watch_time_seconds = models.IntegerField(default=0)
    last_watched_date = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'learning_progress'
        verbose_name = 'Learning Progress'
        verbose_name_plural = 'Learning Progress Records'
        unique_together = ('user', 'video')

    def __str__(self):
        return f"{self.user.username} watched {self.video.title} ({self.completion_percentage}%)"


class LearningQuestion(TenantModel):
    video = models.ForeignKey(LearningVideo, on_delete=models.CASCADE, related_name='questions')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    question = models.TextField()
    answer = models.TextField(blank=True, null=True)
    question_date = models.DateTimeField(auto_now_add=True)
    answer_date = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'learning_question'
        verbose_name = 'Learning Question'
        verbose_name_plural = 'Learning Questions'
        ordering = ['-question_date']

    def __str__(self):
        return f"Question by {self.user.username} on {self.video.title}"


class LearningComment(TenantModel):
    video = models.ForeignKey(LearningVideo, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    comment = models.TextField()
    parent_comment = models.ForeignKey('self', on_delete=models.CASCADE, blank=True, null=True, related_name='replies')
    created_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'learning_comment'
        verbose_name = 'Learning Comment'
        verbose_name_plural = 'Learning Comments'
        ordering = ['created_date']

    def __str__(self):
        return f"Comment by {self.user.username} on {self.video.title}"


class LearningRating(TenantModel):
    video = models.ForeignKey(LearningVideo, on_delete=models.CASCADE, related_name='ratings')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rating = models.IntegerField()  # 1 to 5 stars
    created_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'learning_rating'
        verbose_name = 'Learning Rating'
        verbose_name_plural = 'Learning Ratings'
        unique_together = ('user', 'video')

    def __str__(self):
        return f"{self.user.username} rated {self.video.title}: {self.rating} stars"
