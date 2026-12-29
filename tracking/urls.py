from django.urls import path

from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('api/live-state/', views.live_state, name='live_state'),
    path('api/gps/ingest/', views.ingest_gps, name='ingest_gps'),
]
