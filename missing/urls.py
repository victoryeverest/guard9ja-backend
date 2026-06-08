"""
Missing persons URL routes
"""
from django.urls import path
from . import views

urlpatterns = [
    # Missing Persons
    path('register/', views.RegisterMissingPersonView.as_view(), name='register_missing'),
    path('list/', views.MissingPersonListView.as_view(), name='missing_list'),
    path('search/', views.MissingPersonSearchView.as_view(), name='missing_search'),
    path('my-reports/', views.MyReportedMissingView.as_view(), name='my_missing_reports'),
    path('<uuid:pk>/', views.MissingPersonDetailView.as_view(), name='missing_detail'),
    path('<uuid:pk>/update-status/', views.UpdateMissingPersonStatusView.as_view(), name='update_missing_status'),

    # Sighting Reports
    path('sighting/report/', views.ReportSightingView.as_view(), name='report_sighting'),
    path('<uuid:person_id>/sightings/', views.SightingListView.as_view(), name='sighting_list'),
    path('<uuid:person_id>/sightings/map/', views.SightingMapView.as_view(), name='sighting_map'),

    # Negotiation Logs
    path('<uuid:person_id>/negotiation/create/', views.CreateNegotiationLogView.as_view(), name='create_negotiation'),
    path('<uuid:person_id>/negotiation/list/', views.NegotiationLogListView.as_view(), name='negotiation_list'),
    path('<uuid:person_id>/negotiation/analysis/', views.NegotiationAnalysisView.as_view(), name='negotiation_analysis'),

    # Support Groups
    path('support-groups/', views.SupportGroupListView.as_view(), name='support_groups'),
    path('support-groups/create/', views.CreateSupportGroupView.as_view(), name='create_support_group'),
    path('support-groups/<uuid:pk>/join/', views.JoinSupportGroupView.as_view(), name='join_group'),
    path('support-groups/<uuid:pk>/leave/', views.LeaveSupportGroupView.as_view(), name='leave_group'),
]
