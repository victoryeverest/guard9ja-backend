"""
Module 4: Safe Route Navigator

Core features:
- Security-rated routes based on incident data
- High-risk road segment flagging
- Safest travel time suggestions
- Nearest safe havens along routes
- Convoy coordination for group travel
"""
import uuid
from django.db import models
from django.conf import settings


class RoadSegment(models.Model):
    """A segment of road with security rating."""

    RISK_LEVEL_CHOICES = [
        ('safe', 'Safe'),
        ('low_risk', 'Low Risk'),
        ('medium_risk', 'Medium Risk'),
        ('high_risk', 'High Risk'),
        ('extreme_risk', 'Extreme Risk - Avoid'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, help_text="Road/highway name e.g., Abuja-Kaduna Expressway")
    segment_start = models.CharField(max_length=255, help_text="Start point description")
    segment_end = models.CharField(max_length=255, help_text="End point description")

    # Geographic coordinates (polyline for the segment)
    start_latitude = models.FloatField()
    start_longitude = models.FloatField()
    end_latitude = models.FloatField()
    end_longitude = models.FloatField()
    waypoints = models.JSONField(default=list, blank=True, help_text="List of [lat, lng] coordinates along the segment")

    # Risk assessment
    risk_level = models.CharField(max_length=20, choices=RISK_LEVEL_CHOICES, default='low_risk')
    risk_score = models.FloatField(default=0.1, help_text="0.0 (safe) to 1.0 (extremely dangerous)")
    incident_count_30d = models.PositiveIntegerField(default=0)
    incident_count_90d = models.PositiveIntegerField(default=0)

    # Travel info
    distance_km = models.FloatField(help_text="Segment distance in km")
    estimated_time_minutes = models.PositiveIntegerField(help_text="Estimated travel time in minutes")
    safe_travel_hours = models.JSONField(
        default=list,
        help_text="List of safe hour ranges, e.g., [[6,9], [14,17]] meaning 6AM-9AM and 2PM-5PM are safe"
    )
    dangerous_hours = models.JSONField(
        default=list,
        help_text="Hours to avoid, e.g., [[0,5]] meaning midnight to 5AM is dangerous"
    )

    # Last updated
    last_incident = models.DateTimeField(blank=True, null=True)
    last_assessed = models.DateTimeField(auto_now=True)
    assessed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True
    )

    state = models.CharField(max_length=50, blank=True)

    class Meta:
        db_table = 'routes_segment'
        ordering = ['name']
        indexes = [
            models.Index(fields=['risk_level']),
            models.Index(fields=['risk_score']),
            models.Index(fields=['state']),
        ]

    def __str__(self):
        return f"{self.name}: {self.segment_start} → {self.segment_end} ({self.risk_level})"


class Route(models.Model):
    """A complete route composed of multiple road segments."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    origin = models.CharField(max_length=255)
    destination = models.CharField(max_length=255)
    origin_latitude = models.FloatField()
    origin_longitude = models.FloatField()
    destination_latitude = models.FloatField()
    destination_longitude = models.FloatField()

    segments = models.ManyToManyField(RoadSegment, related_name='routes', through='RouteSegment')

    # Overall rating
    overall_risk_score = models.FloatField(default=0.0)
    total_distance_km = models.FloatField(default=0.0)
    total_time_minutes = models.PositiveIntegerField(default=0)

    # Alternative
    is_recommended = models.BooleanField(default=False)
    alternative_to = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'routes_route'
        ordering = ['overall_risk_score']

    def __str__(self):
        return f"{self.origin} → {self.destination} (risk: {self.overall_risk_score:.2f})"


class RouteSegment(models.Model):
    """Through table for route-segment relationship with ordering."""
    route = models.ForeignKey(Route, on_delete=models.CASCADE)
    segment = models.ForeignKey(RoadSegment, on_delete=models.CASCADE)
    order = models.PositiveIntegerField(help_text="Order of segment in route")

    class Meta:
        db_table = 'routes_route_segment'
        ordering = ['order']


class Convoy(models.Model):
    """A coordinated group traveling together for safety."""

    STATUS_CHOICES = [
        ('forming', 'Forming'),
        ('ready', 'Ready to Depart'),
        ('in_transit', 'In Transit'),
        ('arrived', 'Arrived Safely'),
        ('sos_active', 'SOS Active'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name='convoys')
    organizer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='organized_convoys')
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, through='ConvoyMembership', related_name='convoys')

    name = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='forming')

    departure_time = models.DateTimeField()
    meeting_point = models.TextField()
    meeting_point_latitude = models.FloatField()
    meeting_point_longitude = models.FloatField()

    max_members = models.PositiveIntegerField(default=10)
    vehicle_count = models.PositiveIntegerField(default=1)
    is_armed_security = models.BooleanField(default=False, help_text="Has armed security escort")

    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'routes_convoy'
        ordering = ['departure_time']

    def __str__(self):
        return f"Convoy: {self.route.origin} → {self.route.destination} at {self.departure_time}"


class ConvoyMembership(models.Model):
    """Membership in a convoy group."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    convoy = models.ForeignKey(Convoy, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    vehicle_description = models.CharField(max_length=255, blank=True)
    number_of_passengers = models.PositiveIntegerField(default=1)
    has_walkie_talkie = models.BooleanField(default=False)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'routes_convoy_membership'
        unique_together = ['convoy', 'user']


class TravelAdvisory(models.Model):
    """Official or community travel advisory for a road/area."""

    ADVISORY_TYPE = [
        ('warning', 'Warning'),
        ('avoid', 'Avoid This Route'),
        ('caution', 'Caution'),
        ('safe', 'Confirmed Safe'),
        ('military_operation', 'Military Operation in Area'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    road_segment = models.ForeignKey(RoadSegment, on_delete=models.CASCADE, related_name='advisories', null=True, blank=True)
    title = models.CharField(max_length=255)
    description = models.TextField()
    advisory_type = models.CharField(max_length=25, choices=ADVISORY_TYPE)
    is_active = models.BooleanField(default=True)

    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField(blank=True, null=True)

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'routes_advisory'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['is_active', '-created_at']),
        ]

    def __str__(self):
        return f"[{self.advisory_type}] {self.title}"
