"""
URL configuration for MindZen ERP.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from reporting.views import DashboardView, HomeView

# Admin Customization
admin.site.site_header = "Sama'a Plastic"
admin.site.site_title = "Sama'a Plastic Portal"
admin.site.index_title = "Modules"

urlpatterns = [
    path('admin/', admin.site.urls),
    path('sales/', include('sales.urls')),
    path('purchase/', include('purchase.urls')),
    path('van/', include('van_sales.urls')),
    path('reporting/', include('reporting.urls')),
    path('', HomeView.as_view(), name='home'),
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
] + static(settings.STATIC_URL, document_root=settings.STATICFILES_DIRS[0])
