from django.contrib import admin
from .models import RoadSegment, Route, RouteSegment, Convoy, ConvoyMembership, TravelAdvisory


@admin.register(RoadSegment)
class RoadSegmentAdmin(admin.ModelAdmin):
    list_display = ['name', 'segment_start', 'segment_end', 'risk_level', 'risk_score', 'distance_km', 'state', 'last_assessed']
    list_filter = ['risk_level', 'state']
    search_fields = ['name', 'segment_start', 'segment_end']
    readonly_fields = ['id', 'last_assessed']


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ['name', 'origin', 'destination', 'overall_risk_score', 'total_distance_km', 'is_recommended', 'created_at']
    list_filter = ['is_recommended']
    search_fields = ['name', 'origin', 'destination']
    readonly_fields = ['id', 'created_at', 'updated_at']


@admin.register(RouteSegment)
class RouteSegmentAdmin(admin.ModelAdmin):
    list_display = ['id', 'route', 'segment', 'order']
    list_filter = ['route']
    readonly_fields = ['id']


@admin.register(Convoy)
class ConvoyAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'route', 'organizer', 'status', 'departure_time', 'max_members', 'is_armed_security']
    list_filter = ['status', 'is_armed_security']
    search_fields = ['name', 'meeting_point', 'notes']
    readonly_fields = ['id', 'created_at']
    date_hierarchy = 'departure_time'


@admin.register(ConvoyMembership)
class ConvoyMembershipAdmin(admin.ModelAdmin):
    list_display = ['id', 'convoy', 'user', 'vehicle_description', 'number_of_passengers', 'has_walkie_talkie', 'joined_at']
    list_filter = ['has_walkie_talkie']
    search_fields = ['vehicle_description']
    readonly_fields = ['id', 'joined_at']


@admin.register(TravelAdvisory)
class TravelAdvisoryAdmin(admin.ModelAdmin):
    list_display = ['id', 'title', 'advisory_type', 'road_segment', 'is_active', 'valid_from', 'valid_until', 'created_at']
    list_filter = ['advisory_type', 'is_active']
    search_fields = ['title', 'description']
    readonly_fields = ['id', 'created_at']
    date_hierarchy = 'created_at'
