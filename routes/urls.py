"""
Routes URL routes
"""
from django.urls import path
from . import views

urlpatterns = [
    # Road Segments
    path('segments/', views.RoadSegmentListView.as_view(), name='segment_list'),
    path('segments/<uuid:pk>/', views.RoadSegmentDetailView.as_view(), name='segment_detail'),
    path('segments/<uuid:pk>/safe-times/', views.SafeTravelTimesView.as_view(), name='safe_travel_times'),
    path('segments/nearby/', views.NearbySegmentsView.as_view(), name='nearby_segments'),

    # Routes
    path('search/', views.RouteSearchView.as_view(), name='route_search'),
    path('<uuid:pk>/', views.RouteDetailView.as_view(), name='route_detail'),

    # Convoys
    path('convoys/', views.ConvoyListView.as_view(), name='convoy_list'),
    path('convoys/create/', views.CreateConvoyView.as_view(), name='create_convoy'),
    path('convoys/<uuid:pk>/', views.ConvoyDetailView.as_view(), name='convoy_detail'),
    path('convoys/<uuid:pk>/join/', views.JoinConvoyView.as_view(), name='join_convoy'),
    path('convoys/<uuid:pk>/leave/', views.LeaveConvoyView.as_view(), name='leave_convoy'),
    path('convoys/<uuid:pk>/status/', views.UpdateConvoyStatusView.as_view(), name='convoy_status'),

    # Travel Advisories
    path('advisories/', views.ActiveAdvisoriesView.as_view(), name='advisories'),
    path('advisories/create/', views.CreateAdvisoryView.as_view(), name='create_advisory'),
]
