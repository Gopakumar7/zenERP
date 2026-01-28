from django.urls import path
from . import views

urlpatterns = [
    path('', views.van_login, name='van_login'),
    path('loading/', views.van_loading, name='van_loading'),
    path('products/', views.product_list, name='van_product_list'),
    path('cart/', views.cart_view, name='van_cart'),
    path('checkout/', views.checkout_view, name='van_checkout'),
    path('close/', views.van_close_session, name='van_close_session'),
    path('api/stock/<int:location_id>/', views.api_get_location_stock, name='api_get_location_stock'),
]
