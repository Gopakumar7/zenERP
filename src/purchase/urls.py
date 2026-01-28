from django.urls import path
from . import views

urlpatterns = [
    path('api/product_cost/<int:product_id>/', views.get_product_cost, name='get_product_cost'),
    path('api/po_lines/<int:po_id>/', views.get_po_lines, name='get_po_lines'),
]
