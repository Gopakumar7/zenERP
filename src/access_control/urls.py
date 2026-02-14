from django.urls import path
from . import views

urlpatterns = [
    # API endpoints
    path('api/group-permissions/<int:group_id>/', views.get_group_permissions, name='get_group_permissions'),
    path('', views.index, name='index'),
]
