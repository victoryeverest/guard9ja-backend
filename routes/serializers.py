"""
Routes serializers
"""
from rest_framework import serializers
from .models import RoadSegment, Route, RouteSegment, Convoy, ConvoyMembership, TravelAdvisory


class RoadSegmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoadSegment
        fields = '__all__'


class RoadSegmentListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing segments."""
    class Meta:
        model = RoadSegment
        fields = [
            'id', 'name', 'segment_start', 'segment_end',
            'risk_level', 'risk_score', 'distance_km',
            'safe_travel_hours', 'dangerous_hours',
        ]


class RouteSegmentSerializer(serializers.ModelSerializer):
    segment_details = RoadSegmentListSerializer(source='segment', read_only=True)

    class Meta:
        model = RouteSegment
        fields = ['route', 'segment', 'order', 'segment_details']


class RouteSerializer(serializers.ModelSerializer):
    segments = RouteSegmentSerializer(source='routesegment_set', many=True, read_only=True)

    class Meta:
        model = Route
        fields = [
            'id', 'name', 'origin', 'destination',
            'origin_latitude', 'origin_longitude',
            'destination_latitude', 'destination_longitude',
            'overall_risk_score', 'total_distance_km', 'total_time_minutes',
            'is_recommended', 'segments', 'created_at',
        ]


class RouteSearchSerializer(serializers.Serializer):
    """Serializer for route search request."""
    origin_latitude = serializers.FloatField()
    origin_longitude = serializers.FloatField()
    destination_latitude = serializers.FloatField()
    destination_longitude = serializers.FloatField()


class ConvoyMembershipSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.get_full_name', read_only=True)

    class Meta:
        model = ConvoyMembership
        fields = ['id', 'convoy', 'user', 'user_name', 'vehicle_description', 'number_of_passengers', 'has_walkie_talkie', 'joined_at']
        read_only_fields = ['id', 'joined_at']


class ConvoySerializer(serializers.ModelSerializer):
    members = ConvoyMembershipSerializer(source='convoymembership_set', many=True, read_only=True)
    member_count = serializers.SerializerMethodField()
    route_name = serializers.CharField(source='route.name', read_only=True)

    class Meta:
        model = Convoy
        fields = [
            'id', 'route', 'route_name', 'organizer', 'name', 'status',
            'departure_time', 'meeting_point', 'meeting_point_latitude',
            'meeting_point_longitude', 'max_members', 'vehicle_count',
            'is_armed_security', 'notes', 'members', 'member_count',
            'created_at',
        ]
        read_only_fields = ['id', 'organizer', 'created_at']

    def get_member_count(self, obj):
        return obj.members.count()


class CreateConvoySerializer(serializers.ModelSerializer):
    class Meta:
        model = Convoy
        fields = [
            'route', 'name', 'departure_time', 'meeting_point',
            'meeting_point_latitude', 'meeting_point_longitude',
            'max_members', 'vehicle_count', 'is_armed_security', 'notes',
        ]


class TravelAdvisorySerializer(serializers.ModelSerializer):
    class Meta:
        model = TravelAdvisory
        fields = '__all__'
        read_only_fields = ['id', 'created_by', 'created_at']
