from django.urls import path
from . import views

urlpatterns = [
    path('create-tenant/', views.create_tenant_view, name='create_tenant'),
]
