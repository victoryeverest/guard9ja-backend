"""
SOS URL routes
"""
from django.urls import path
from . import views

urlpatterns = [
    # SOS Alerts
    path('trigger/', views.TriggerSOSView.as_view(), name='trigger_sos'),
    path('alerts/', views.SOSAlertListView.as_view(), name='sos_alert_list'),
    path('alerts/<uuid:pk>/', views.SOSAlertDetailView.as_view(), name='sos_alert_detail'),
    path('alerts/<uuid:pk>/acknowledge/', views.AcknowledgeSOSView.as_view(), name='acknowledge_sos'),
    path('alerts/<uuid:pk>/resolve/', views.ResolveSOSView.as_view(), name='resolve_sos'),
    path('alerts/<uuid:pk>/cancel/', views.CancelSOSView.as_view(), name='cancel_sos'),

    # Location Streaming
    path('alerts/<uuid:pk>/location/', views.StreamSOSLocationView.as_view(), name='stream_sos_location'),

    # Nearby Alerts
    path('near-me/', views.ActiveSOSNearMeView.as_view(), name='sos_near_me'),

    # Check-In System
    path('check-in/create/', views.CreateCheckInView.as_view(), name='create_check_in'),
    path('check-in/<uuid:pk>/perform/', views.PerformCheckInView.as_view(), name='perform_check_in'),
    path('check-in/<uuid:pk>/complete/', views.CompleteCheckInView.as_view(), name='complete_check_in'),
    path('check-in/my/', views.MyCheckInsView.as_view(), name='my_check_ins'),
]
