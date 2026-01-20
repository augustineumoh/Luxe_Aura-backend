from django.urls import path
from . import views

urlpatterns = [
    path('subscribe/', views.subscribe_newsletter, name='newsletter-subscribe'),
    path('unsubscribe/', views.unsubscribe_newsletter, name='newsletter-unsubscribe'),
]
