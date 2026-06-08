"""
Incident serializers - reporting, mapping, corroboration
"""
from rest_framework import serializers
from .models import IncidentType, IncidentReport, IncidentCorroboration, SafetyZone, AreaRiskScore


class IncidentTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = IncidentType
        fields = '__all__'


class CreateIncidentReportSerializer(serializers.ModelSerializer):
    """Serializer for creating a new incident report (supports anonymous)."""

    class Meta:
        model = IncidentReport
        fields = [
            'is_anonymous', 'reporter_phone',
            'incident_type', 'title', 'description', 'severity',
            'latitude', 'longitude', 'location_description',
            'state', 'lga', 'incident_time', 'photo',
        ]


class IncidentReportSerializer(serializers.ModelSerializer):
    """Full incident report with corroboration count."""
    incident_type_name = serializers.CharField(source='incident_type.name', read_only=True)
    corroboration_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = IncidentReport
        fields = [
            'id', 'reporter', 'is_anonymous',
            'incident_type', 'incident_type_name',
            'title', 'description', 'severity',
            'latitude', 'longitude', 'location_description',
            'state', 'lga',
            'verification_status', 'corroboration_count',
            'incident_time', 'status', 'expires_at',
            'photo', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'reporter', 'verification_status', 'corroboration_count', 'created_at', 'updated_at']


class IncidentMapSerializer(serializers.Serializer):
    """Lightweight serializer for map display."""
    id = serializers.UUIDField()
    title = serializers.CharField()
    severity = serializers.FloatField()
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()
    verification_status = serializers.CharField()
    incident_type_name = serializers.CharField()
    incident_time = serializers.DateTimeField()
    status = serializers.CharField()


class IncidentCorroborationSerializer(serializers.ModelSerializer):
    class Meta:
        model = IncidentCorroboration
        fields = ['id', 'incident', 'corroboration_type', 'comment', 'latitude', 'longitude', 'created_at']
        read_only_fields = ['id', 'user', 'created_at']


class CreateCorroborationSerializer(serializers.ModelSerializer):
    class Meta:
        model = IncidentCorroboration
        fields = ['incident', 'corroboration_type', 'comment', 'latitude', 'longitude']


class SafetyZoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = SafetyZone
        fields = '__all__'


class AreaRiskScoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = AreaRiskScore
        fields = '__all__'


class HeatmapDataSerializer(serializers.Serializer):
    """Serializer for heatmap data points."""
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()
    risk_score = serializers.FloatField()
    incident_count = serializers.IntegerField()
    trend = serializers.CharField()
