# cart/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'products', views.ProductViewSet, basename='product')

urlpatterns = [
    path('', include(router.urls)),
    path('cart/add/', views.add_to_cart, name='cart-add'),
    path('cart/', views.get_cart, name='cart-list'),
    path('cart/<int:pk>/update-quantity/', views.update_cart_item, name='cart-update'),
    path('cart/<int:pk>/', views.delete_cart_item, name='cart-delete'),
    path('cart/clear/', views.clear_cart, name='cart-clear'),
    path('cart/products/search/', views.ProductViewSet.as_view({'get': 'search_products'}), name='product-search'),
]