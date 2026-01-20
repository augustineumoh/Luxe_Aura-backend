# orders/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    OrderViewSet,
    paystack_webhook,
    verify_payment_callback,
    sales_report,
    customer_insights,
    inventory_performance,
    dashboard_stats,
)

router = DefaultRouter()
router.register(r"orders", OrderViewSet, basename="order")

urlpatterns = [
    # Keep router first (authenticated endpoints)
    path("", include(router.urls)),

    # Public plain-Django callback for Paystack redirect (must NOT be claimed by the router)
    path("orders/verify-payment-callback/", verify_payment_callback, name="verify-payment-callback"),

    # Webhook (DRF view)
    path("webhook/paystack/", paystack_webhook, name="paystack-webhook"),

    # Analytics (admin-only DRF endpoints)
    path("analytics/sales-report/", sales_report, name="sales-report"),
    path("analytics/customer-insights/", customer_insights, name="customer-insights"),
    path("analytics/inventory-performance/", inventory_performance, name="inventory-performance"),
    path("analytics/dashboard/", dashboard_stats, name="dashboard-stats"),
]