"""
Incident URL routes
"""
from django.urls import path
from . import views

urlpatterns = [
    # Incident Types
    path('types/', views.IncidentTypeListView.as_view(), name='incident_types'),

    # Incident Reports
    path('report/', views.ReportIncidentView.as_view(), name='report_incident'),
    path('list/', views.IncidentListView.as_view(), name='incident_list'),
    path('<uuid:pk>/', views.IncidentDetailView.as_view(), name='incident_detail'),
    path('map/', views.IncidentMapView.as_view(), name='incident_map'),

    # Corroboration
    path('corroborate/', views.CorroborateIncidentView.as_view(), name='corroborate_incident'),

    # Heatmap & Stats
    path('heatmap/', views.HeatmapView.as_view(), name='heatmap'),
    path('stats/', views.IncidentStatsView.as_view(), name='incident_stats'),

    # Safety Zones
    path('safety-zones/', views.SafetyZoneListView.as_view(), name='safety_zones'),
    path('safety-zones/create/', views.CreateSafetyZoneView.as_view(), name='create_safety_zone'),
]
