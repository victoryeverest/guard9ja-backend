"""
Community watch serializers
"""
from rest_framework import serializers
from .models import (
    Community, CommunityMembership, CommunityLeadership,
    PatrolShift, PatrolAssignment, PatrolLog,
    CommunityAlert, InterCommunityMessage, EvidenceDocument,
)


class CommunityMembershipSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)

    class Meta:
        model = CommunityMembership
        fields = ['id', 'community', 'user', 'user_name', 'role', 'status', 'can_receive_alerts', 'can_patrol', 'joined_at']
        read_only_fields = ['id', 'joined_at']


class CommunityLeadershipSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)

    class Meta:
        model = CommunityLeadership
        fields = ['id', 'community', 'user', 'user_name', 'position', 'assigned_at']
        read_only_fields = ['id', 'assigned_at']


class CommunitySerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()
    leaders_list = CommunityLeadershipSerializer(source='communityleadership_set', many=True, read_only=True)

    class Meta:
        model = Community
        fields = [
            'id', 'name', 'description', 'state', 'lga', 'community_location',
            'center_latitude', 'center_longitude', 'coverage_radius_km',
            'created_by', 'is_active', 'is_verified', 'max_members',
            'has_drone', 'has_walkie_talkies', 'has_vigilante_group',
            'total_patrols', 'total_incidents_reported', 'total_alerts_sent',
            'member_count', 'leaders_list', 'created_at',
        ]
        read_only_fields = ['id', 'created_by', 'is_verified', 'total_patrols', 'total_incidents_reported', 'total_alerts_sent', 'created_at']

    def get_member_count(self, obj):
        return obj.members.filter(communitymembership__status='active').count()


class CreateCommunitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Community
        fields = [
            'name', 'description', 'state', 'lga', 'community_location',
            'center_latitude', 'center_longitude', 'coverage_radius_km',
            'max_members', 'has_drone', 'has_walkie_talkies', 'has_vigilante_group',
        ]


class PatrolAssignmentSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)

    class Meta:
        model = PatrolAssignment
        fields = ['id', 'shift', 'user', 'user_name', 'is_lead', 'checked_in', 'checked_in_at']
        read_only_fields = ['id', 'assigned_at', 'checked_in', 'checked_in_at']


class PatrolShiftSerializer(serializers.ModelSerializer):
    members_list = PatrolAssignmentSerializer(source='patrolassignment_set', many=True, read_only=True)
    community_name = serializers.CharField(source='community.name', read_only=True)
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = PatrolShift
        fields = [
            'id', 'community', 'community_name', 'created_by',
            'start_time', 'end_time', 'status',
            'patrol_area', 'patrol_route', 'checkpoints',
            'members_list', 'member_count', 'notes', 'created_at',
        ]
        read_only_fields = ['id', 'created_by', 'created_at']

    def get_member_count(self, obj):
        return obj.members.count()


class CreatePatrolShiftSerializer(serializers.ModelSerializer):
    member_ids = serializers.ListField(child=serializers.UUIDField(), write_only=True, required=False)

    class Meta:
        model = PatrolShift
        fields = [
            'community', 'start_time', 'end_time',
            'patrol_area', 'patrol_route', 'checkpoints',
            'notes', 'member_ids',
        ]


class PatrolLogSerializer(serializers.ModelSerializer):
    reported_by_name = serializers.CharField(source='reported_by.get_full_name', read_only=True)

    class Meta:
        model = PatrolLog
        fields = [
            'id', 'shift', 'reported_by', 'reported_by_name',
            'log_type', 'description', 'latitude', 'longitude',
            'photo', 'timestamp',
        ]
        read_only_fields = ['id', 'reported_by', 'timestamp']


class CommunityAlertSerializer(serializers.ModelSerializer):
    sent_by_name = serializers.CharField(source='sent_by.get_full_name', read_only=True)
    community_name = serializers.CharField(source='community.name', read_only=True)

    class Meta:
        model = CommunityAlert
        fields = [
            'id', 'community', 'community_name', 'sent_by', 'sent_by_name',
            'priority', 'title', 'message',
            'latitude', 'longitude',
            'also_notify_neighboring', 'is_active',
            'created_at', 'expires_at',
        ]
        read_only_fields = ['id', 'sent_by', 'created_at']


class InterCommunityMessageSerializer(serializers.ModelSerializer):
    sender_community_name = serializers.CharField(source='sender_community.name', read_only=True)
    recipient_community_name = serializers.CharField(source='recipient_community.name', read_only=True)

    class Meta:
        model = InterCommunityMessage
        fields = [
            'id', 'sender_community', 'sender_community_name',
            'recipient_community', 'recipient_community_name',
            'sender', 'subject', 'message',
            'is_read', 'sent_at',
        ]
        read_only_fields = ['id', 'sender', 'is_read', 'sent_at']


class EvidenceDocumentSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(source='uploaded_by.get_full_name', read_only=True)

    class Meta:
        model = EvidenceDocument
        fields = [
            'id', 'community', 'uploaded_by', 'uploaded_by_name',
            'title', 'description', 'evidence_type', 'file',
            'incident_date', 'location_description',
            'latitude', 'longitude',
            'is_verified', 'created_at',
        ]
        read_only_fields = ['id', 'uploaded_by', 'is_verified', 'created_at']
