"""
SOS serializers - alert creation, location updates, check-ins
"""
from rest_framework import serializers
from .models import SOSAlert, SOSLocationUpdate, CheckIn, SOSNotificationLog


class SOSLocationUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = SOSLocationUpdate
        fields = ['id', 'latitude', 'longitude', 'accuracy_meters', 'speed_mps', 'heading', 'timestamp']
        read_only_fields = ['id', 'timestamp']


class CreateSOSAlertSerializer(serializers.ModelSerializer):
    """Serializer for triggering a new SOS alert."""

    class Meta:
        model = SOSAlert
        fields = [
            'trigger_method', 'latitude', 'longitude', 'accuracy_meters',
            'location_description', 'route_name', 'destination', 'estimated_arrival',
        ]


class SOSAlertSerializer(serializers.ModelSerializer):
    """Full SOS alert serializer with nested location updates."""
    location_updates = SOSLocationUpdateSerializer(many=True, read_only=True)
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)

    class Meta:
        model = SOSAlert
        fields = [
            'id', 'user', 'user_name', 'status', 'trigger_method',
            'latitude', 'longitude', 'accuracy_meters', 'location_description',
            'route_name', 'destination', 'estimated_arrival',
            'audio_recording', 'is_recording',
            'triggered_at', 'acknowledged_at', 'resolved_at',
            'resolved_by', 'resolution_notes',
            'location_updates',
        ]
        read_only_fields = ['id', 'user', 'triggered_at', 'acknowledged_at', 'resolved_at', 'resolved_by']


class SOSAlertListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing alerts."""
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)

    class Meta:
        model = SOSAlert
        fields = [
            'id', 'user_name', 'status', 'trigger_method',
            'latitude', 'longitude', 'location_description',
            'triggered_at', 'resolved_at',
        ]


class UpdateSOSLocationSerializer(serializers.Serializer):
    """Serializer for streaming location updates during an active SOS."""
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()
    accuracy_meters = serializers.FloatField(required=False)
    speed_mps = serializers.FloatField(required=False)
    heading = serializers.FloatField(required=False)


class CreateCheckInSerializer(serializers.ModelSerializer):
    """Serializer for creating a travel check-in."""

    class Meta:
        model = CheckIn
        fields = [
            'route_name', 'origin_latitude', 'origin_longitude',
            'destination', 'estimated_travel_minutes', 'notify_contacts',
        ]


class CheckInSerializer(serializers.ModelSerializer):
    """Full check-in serializer."""
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)

    class Meta:
        model = CheckIn
        fields = [
            'id', 'user', 'user_name', 'status',
            'route_name', 'origin_latitude', 'origin_longitude',
            'destination', 'estimated_travel_minutes',
            'next_check_in_at', 'last_checked_in_at',
            'notify_contacts', 'sos_alert',
            'created_at', 'completed_at',
        ]
        read_only_fields = ['id', 'user', 'status', 'next_check_in_at', 'last_checked_in_at', 'sos_alert', 'completed_at']


class PerformCheckInSerializer(serializers.Serializer):
    """Serializer for performing a check-in (confirming safety)."""
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()


class SOSNotificationLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = SOSNotificationLog
        fields = '__all__'
