# accounts/urls.py
from rest_framework.routers import DefaultRouter
from django.urls import path, include  # ✅ Add 'include' here
from .views import WishlistViewSet, LoyaltyPointsViewSet, purchase_history
from .views import (
    RegisterView, 
    login_view, 
    current_user, 
    logout_view,
    ProfileView,
    change_password,
    AddressListCreateView,
    AddressDetailView,
    forgot_password,
    reset_password,          # ✅ ADD
    validate_reset_token,
)

router = DefaultRouter()
router.register(r'wishlist', WishlistViewSet, basename='wishlist')
router.register(r'loyalty', LoyaltyPointsViewSet, basename='loyalty')

urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path('user/', current_user, name='current_user'),
    path('profile/', ProfileView.as_view(), name='profile'),
    path('change-password/', change_password, name='change_password'),
    path('addresses/', AddressListCreateView.as_view(), name='address-list'),
    path('addresses/<int:pk>/', AddressDetailView.as_view(), name='address-detail'),
    path('purchase-history/', purchase_history, name='purchase-history'),
    path('forgot-password/', forgot_password, name='forgot_password'),
    path('reset-password/', reset_password, name='reset_password'),
    path('validate-reset-token/', validate_reset_token, name='validate_reset_token'),

    # ✅ ADD THIS LINE - Include router URLs
    path('', include(router.urls)),
]