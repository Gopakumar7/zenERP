from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views, api_views

router = DefaultRouter()
router.register(r'invoices', api_views.InvoiceViewSet, basename='api-invoice')
router.register(r'customers', api_views.CustomerViewSet, basename='api-customer')
router.register(r'products', api_views.ProductViewSet, basename='api-product')
router.register(r'taxes', api_views.TaxViewSet, basename='api-tax')
router.register(r'uoms', api_views.UomViewSet, basename='api-uom')
router.register(r'batches', api_views.BatchViewSet, basename='api-batch')

urlpatterns = [
    # APIs
    path('api/v1/', include(router.urls)),
    path('api/v1/config/', api_views.company_config_view, name='api-company-config'),
    path('api/v1/zatca/onboard/', api_views.zatca_onboard_simulation, name='api-zatca-onboard'),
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
