"""
URL configuration for luxe_aura project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView

# public (plain Django) Paystack callback view
from orders.views import verify_payment_callback

# JWT views
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("paystack/verify/", verify_payment_callback, name="paystack-verify"),
    path("api/auth/", include("accounts.urls")),
    path("api/", include("cart.urls")),
    path("api/", include("catalog.urls")),
    path("api/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/", include("orders.urls")),
    path("", RedirectView.as_view(url="/admin/", permanent=False)),
    path("api/notifictions/", include("notifictions.urls")),
]

# Serve media files in DEBUG
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)


# project/urls.py (add import)
from django.http import JsonResponse
def debug_ping(request):
    return JsonResponse({"ok": True, "path": request.path})
# then add path near top of urlpatterns (so it's easy to curl)
path("debug/ping/", debug_ping, name="debug-ping"),