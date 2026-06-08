"""
Community watch URL routes
"""
from django.urls import path
from . import views

urlpatterns = [
    # Community Management
    path('create/', views.CreateCommunityView.as_view(), name='create_community'),
    path('list/', views.CommunityListView.as_view(), name='community_list'),
    path('<uuid:pk>/', views.CommunityDetailView.as_view(), name='community_detail'),
    path('<uuid:pk>/join/', views.JoinCommunityView.as_view(), name='join_community'),
    path('<uuid:pk>/leave/', views.LeaveCommunityView.as_view(), name='leave_community'),
    path('<uuid:community_pk>/members/<uuid:user_pk>/approve/', views.ApproveMemberView.as_view(), name='approve_member'),
    path('nearby/', views.NearbyCommunitiesView.as_view(), name='nearby_communities'),

    # Patrol Management
    path('patrol/create/', views.CreatePatrolShiftView.as_view(), name='create_patrol'),
    path('patrol/list/', views.PatrolShiftListView.as_view(), name='patrol_list'),
    path('patrol/<uuid:pk>/check-in/', views.PatrolCheckInViewView.as_view(), name='patrol_check_in'),
    path('patrol/log/', views.CreatePatrolLogView.as_view(), name='create_patrol_log'),

    # Community Alerts
    path('alert/send/', views.SendCommunityAlertView.as_view(), name='send_alert'),
    path('alert/list/', views.CommunityAlertsView.as_view(), name='alert_list'),

    # Inter-Community Communication
    path('message/send/', views.SendInterCommunityMessageView.as_view(), name='send_inter_message'),
    path('message/list/', views.InterCommunityMessagesView.as_view(), name='inter_messages'),

    # Evidence
    path('evidence/upload/', views.UploadEvidenceView.as_view(), name='upload_evidence'),
    path('evidence/list/', views.EvidenceListView.as_view(), name='evidence_list'),
]
