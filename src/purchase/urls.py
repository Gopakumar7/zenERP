from django.urls import path
from . import views

urlpatterns = [
    path('api/product_cost/<int:product_id>/', views.get_product_cost, name='get_product_cost'),
    path('api/po_lines/<int:po_id>/', views.get_po_lines, name='get_po_lines'),
    path('api/po_lines/<int:po_id>/', views.get_po_lines, name='get_po_lines'),
    path('api/vendor_pos/<int:vendor_id>/', views.get_vendor_pos, name='get_vendor_pos'),
    path('api/vendor_details/<int:vendor_id>/', views.get_vendor_details, name='get_vendor_details'),
]
