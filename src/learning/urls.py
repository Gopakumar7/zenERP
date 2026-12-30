from django.urls import path
from .views import LearningHubView
from .api_views import (
    get_categories_and_videos,
    get_video_details,
    update_progress,
    add_question,
    add_comment,
    add_rating,
    admin_analytics_dashboard,
    admin_answer_question,
    admin_manage_video
)

app_name = 'learning'

urlpatterns = [
    path('', LearningHubView.as_view(), name='hub'),
    path('api/categories/', get_categories_and_videos, name='api_categories'),
    path('api/videos/<int:video_id>/', get_video_details, name='api_video_details'),
    path('api/progress/update/', update_progress, name='api_update_progress'),
    path('api/questions/', add_question, name='api_add_question'),
    path('api/comments/', add_comment, name='api_add_comment'),
    path('api/ratings/', add_rating, name='api_add_rating'),
    
    # Admin URLs
    path('api/admin/analytics/', admin_analytics_dashboard, name='api_admin_analytics'),
    path('api/admin/questions/answer/', admin_answer_question, name='api_admin_answer'),
    path('api/admin/videos/', admin_manage_video, name='api_admin_manage_video'),
]
