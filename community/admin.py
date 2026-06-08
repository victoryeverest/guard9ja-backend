from django.contrib import admin
from .models import (
    Community, CommunityMembership, CommunityLeadership,
    PatrolShift, PatrolAssignment, PatrolLog,
    CommunityAlert, InterCommunityMessage, EvidenceDocument,
)


@admin.register(Community)
class CommunityAdmin(admin.ModelAdmin):
    list_display = ['name', 'community_location', 'state', 'lga', 'is_active', 'is_verified', 'max_members', 'created_at']
    list_filter = ['is_active', 'is_verified', 'state', 'has_drone', 'has_walkie_talkies', 'has_vigilante_group']
    search_fields = ['name', 'description', 'community_location', 'state', 'lga']
    readonly_fields = ['id', 'created_at', 'updated_at']
    date_hierarchy = 'created_at'


@admin.register(CommunityMembership)
class CommunityMembershipAdmin(admin.ModelAdmin):
    list_display = ['id', 'community', 'user', 'role', 'status', 'can_receive_alerts', 'can_patrol', 'joined_at']
    list_filter = ['role', 'status', 'can_receive_alerts', 'can_patrol']
    search_fields = ['community__name', 'user__username', 'phone_number']
    readonly_fields = ['id', 'joined_at']


@admin.register(CommunityLeadership)
class CommunityLeadershipAdmin(admin.ModelAdmin):
    list_display = ['id', 'community', 'user', 'position', 'assigned_at']
    list_filter = ['position']
    search_fields = ['community__name', 'user__username']
    readonly_fields = ['id', 'assigned_at']


@admin.register(PatrolShift)
class PatrolShiftAdmin(admin.ModelAdmin):
    list_display = ['id', 'community', 'status', 'start_time', 'end_time', 'created_by', 'created_at']
    list_filter = ['status']
    search_fields = ['community__name', 'patrol_area', 'notes']
    readonly_fields = ['id', 'created_at']
    date_hierarchy = 'start_time'


@admin.register(PatrolAssignment)
class PatrolAssignmentAdmin(admin.ModelAdmin):
    list_display = ['id', 'shift', 'user', 'is_lead', 'checked_in', 'checked_in_at', 'assigned_at']
    list_filter = ['is_lead', 'checked_in']
    search_fields = ['shift__community__name', 'user__username']
    readonly_fields = ['id', 'assigned_at']


@admin.register(PatrolLog)
class PatrolLogAdmin(admin.ModelAdmin):
    list_display = ['id', 'shift', 'reported_by', 'log_type', 'timestamp']
    list_filter = ['log_type']
    search_fields = ['description']
    readonly_fields = ['id', 'timestamp']
    date_hierarchy = 'timestamp'


@admin.register(CommunityAlert)
class CommunityAlertAdmin(admin.ModelAdmin):
    list_display = ['id', 'community', 'priority', 'title', 'sent_by', 'is_active', 'created_at']
    list_filter = ['priority', 'is_active']
    search_fields = ['title', 'message', 'community__name']
    readonly_fields = ['id', 'created_at']
    date_hierarchy = 'created_at'


@admin.register(InterCommunityMessage)
class InterCommunityMessageAdmin(admin.ModelAdmin):
    list_display = ['id', 'sender_community', 'recipient_community', 'sender', 'subject', 'is_read', 'sent_at']
    list_filter = ['is_read']
    search_fields = ['subject', 'message', 'sender_community__name', 'recipient_community__name']
    readonly_fields = ['id', 'sent_at']
    date_hierarchy = 'sent_at'


@admin.register(EvidenceDocument)
class EvidenceDocumentAdmin(admin.ModelAdmin):
    list_display = ['id', 'title', 'community', 'evidence_type', 'uploaded_by', 'is_verified', 'incident_date', 'created_at']
    list_filter = ['evidence_type', 'is_verified']
    search_fields = ['title', 'description', 'location_description']
    readonly_fields = ['id', 'created_at']
    date_hierarchy = 'created_at'
