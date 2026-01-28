from django.urls import path
from . import views

urlpatterns = [
    # APIs
    path('product_details/<int:product_id>/', views.get_product_details, name='get_product_details'),
    path('api/customer_details/<int:customer_id>/', views.get_customer_details, name='get_customer_details'),
    path('api/stock_check/<int:product_id>/', views.get_stock_check, name='get_stock_check'),
    path('api/price_history/<int:customer_id>/<int:product_id>/', views.get_price_history, name='get_price_history'),

    # Quotation Views (Legacy - Removed in favor of Admin)
    # Quotation Views
    path('quotations/', views.QuotationListView.as_view(), name='quotation_list'),
    path('quotations/create/', views.QuotationCreateView.as_view(), name='quotation_create'),
    path('quotations/<int:pk>/', views.QuotationDetailView.as_view(), name='quotation_detail'),
    path('quotations/<int:pk>/action/<str:action>/', views.quotation_action, name='quotation_action'),
]
