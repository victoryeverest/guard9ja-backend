"""
Missing persons serializers
"""
from rest_framework import serializers
from .models import MissingPerson, SightingReport, NegotiationLog, FamilySupportGroup, GroupMembership


class MissingPersonSerializer(serializers.ModelSerializer):
    reported_by_name = serializers.CharField(source='reported_by.get_full_name', read_only=True)

    class Meta:
        model = MissingPerson
        fields = [
            'id', 'reported_by', 'reported_by_name', 'reporter_relationship',
            'full_name', 'gender', 'age', 'age_approximate', 'photo',
            'height_cm', 'weight_kg', 'distinguishing_features', 'clothing_description',
            'health_conditions', 'status', 'last_seen_location',
            'last_seen_latitude', 'last_seen_longitude',
            'last_seen_date', 'last_seen_time', 'circumstances',
            'suspected_perpetrators', 'contact_phone', 'contact_email',
            'is_contact_public', 'state', 'lga',
            'is_active', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'reported_by', 'created_at', 'updated_at']


class CreateMissingPersonSerializer(serializers.ModelSerializer):
    class Meta:
        model = MissingPerson
        fields = [
            'reporter_relationship', 'full_name', 'gender', 'age', 'age_approximate',
            'photo', 'height_cm', 'weight_kg', 'distinguishing_features',
            'clothing_description', 'health_conditions', 'status',
            'last_seen_location', 'last_seen_latitude', 'last_seen_longitude',
            'last_seen_date', 'last_seen_time', 'circumstances',
            'suspected_perpetrators', 'contact_phone', 'contact_email',
            'is_contact_public', 'state', 'lga',
        ]


class MissingPersonSearchSerializer(serializers.ModelSerializer):
    """Lightweight serializer for search results."""
    class Meta:
        model = MissingPerson
        fields = [
            'id', 'full_name', 'gender', 'age', 'photo', 'status',
            'last_seen_location', 'last_seen_date', 'state', 'lga', 'is_active',
        ]


class SightingReportSerializer(serializers.ModelSerializer):
    missing_person_name = serializers.CharField(source='missing_person.full_name', read_only=True)

    class Meta:
        model = SightingReport
        fields = [
            'id', 'missing_person', 'missing_person_name',
            'is_anonymous', 'confidence', 'sighting_description',
            'sighting_date', 'sighting_time',
            'latitude', 'longitude', 'location_description',
            'direction_heading', 'number_of_captors', 'captor_description',
            'vehicle_description', 'photo', 'has_been_verified',
            'created_at',
        ]
        read_only_fields = ['id', 'reporter', 'has_been_verified', 'verified_by', 'created_at']


class CreateSightingReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = SightingReport
        fields = [
            'missing_person', 'is_anonymous', 'reporter_phone',
            'confidence', 'sighting_description',
            'sighting_date', 'sighting_time',
            'latitude', 'longitude', 'location_description',
            'direction_heading', 'number_of_captors', 'captor_description',
            'vehicle_description', 'photo',
        ]


class NegotiationLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = NegotiationLog
        fields = [
            'id', 'missing_person', 'communication_type', 'contact_number',
            'date_time', 'duration_minutes', 'summary',
            'ransom_amount', 'ransom_currency',
            'caller_cell_tower', 'call_direction',
            'created_at',
        ]
        read_only_fields = ['id', 'logged_by', 'created_at']


class CreateNegotiationLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = NegotiationLog
        fields = [
            'missing_person', 'communication_type', 'contact_number',
            'date_time', 'duration_minutes', 'summary',
            'ransom_amount', 'ransom_currency', 'voice_recording',
            'caller_cell_tower', 'call_direction',
        ]


class FamilySupportGroupSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = FamilySupportGroup
        fields = [
            'id', 'name', 'description', 'state', 'is_private',
            'created_by', 'member_count', 'created_at',
        ]
        read_only_fields = ['id', 'created_by', 'created_at']

    def get_member_count(self, obj):
        return obj.members.count()


class GroupMembershipSerializer(serializers.ModelSerializer):
    class Meta:
        model = GroupMembership
        fields = ['id', 'group', 'user', 'role', 'joined_at']
        read_only_fields = ['id', 'joined_at']
