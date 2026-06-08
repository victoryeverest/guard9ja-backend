"""
Module 2: Crowdsourced Incident Mapping

Core features:
- Anonymous incident reporting
- Verification system (multiple reports increase confidence)
- Real-time security heatmap
- Alert notifications for nearby users
"""
import uuid
from django.db import models
from django.conf import settings


class IncidentType(models.Model):
    """Categories of security incidents."""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True, help_text="Icon identifier for mobile app")
    severity_default = models.FloatField(default=0.5, help_text="Default severity 0-1")

    class Meta:
        db_table = 'incidents_incident_type'

    def __str__(self):
        return self.name


class IncidentReport(models.Model):
    """A crowdsourced report of a security incident."""

    SEVERITY_CHOICES = [
        (0.1, 'Low - Suspicious activity'),
        (0.3, 'Medium - Threat reported'),
        (0.5, 'High - Attack in progress'),
        (0.7, 'Critical - Active kidnapping/attack'),
        (1.0, 'Extreme - Mass casualty event'),
    ]

    VERIFICATION_CHOICES = [
        ('unverified', 'Unverified'),
        ('single_source', 'Single Source'),
        ('partially_verified', 'Partially Verified (2+ sources)'),
        ('verified', 'Verified (3+ sources)'),
        ('confirmed', 'Confirmed by authorities'),
    ]

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('expired', 'Expired'),
        ('resolved', 'Resolved'),
        ('disputed', 'Disputed'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Reporter (can be anonymous)
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='incident_reports'
    )
    is_anonymous = models.BooleanField(default=True)
    reporter_phone = models.CharField(max_length=20, blank=True, help_text="For follow-up, kept private")

    # Incident details
    incident_type = models.ForeignKey(IncidentType, on_delete=models.CASCADE, related_name='incidents')
    title = models.CharField(max_length=255)
    description = models.TextField()
    severity = models.FloatField(choices=SEVERITY_CHOICES, default=0.3)

    # Location
    latitude = models.FloatField()
    longitude = models.FloatField()
    location_description = models.TextField(blank=True)
    state = models.CharField(max_length=50, blank=True)
    lga = models.CharField(max_length=100, blank=True)

    # Verification
    verification_status = models.CharField(max_length=20, choices=VERIFICATION_CHOICES, default='unverified')
    corroboration_count = models.PositiveIntegerField(default=1, help_text="Number of independent reports")

    # Timing
    incident_time = models.DateTimeField(help_text="When the incident occurred")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    expires_at = models.DateTimeField(blank=True, null=True, help_text="When this report becomes stale")

    # Attachments
    photo = models.ImageField(upload_to='incident_photos/', blank=True, null=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'incidents_report'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['latitude', 'longitude']),
            models.Index(fields=['incident_type', 'status']),
            models.Index(fields=['state', 'lga']),
        ]

    def __str__(self):
        return f"[{self.verification_status}] {self.title} at ({self.latitude}, {self.longitude})"


class IncidentCorroboration(models.Model):
    """When another user confirms or adds to an existing incident report."""

    CORROBORATION_CHOICES = [
        ('confirm', 'I confirm this is happening'),
        ('same_area', 'Similar activity in same area'),
        ('dispute', 'This report is inaccurate'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    incident = models.ForeignKey(IncidentReport, on_delete=models.CASCADE, related_name='corroborations')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True
    )
    corroboration_type = models.CharField(max_length=20, choices=CORROBORATION_CHOICES)
    comment = models.TextField(blank=True)
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'incidents_corroboration'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.corroboration_type} for {self.incident.title}"


class SafetyZone(models.Model):
    """Designated safe areas (military checkpoints, police stations, hospitals, etc.)."""

    ZONE_TYPE_CHOICES = [
        ('police_station', 'Police Station'),
        ('military_checkpoint', 'Military Checkpoint'),
        ('hospital', 'Hospital'),
        ('safe_house', 'Community Safe House'),
        ('population_center', 'Populated Area / Market'),
        ('religious_center', 'Church / Mosque'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    zone_type = models.CharField(max_length=30, choices=ZONE_TYPE_CHOICES)
    latitude = models.FloatField()
    longitude = models.FloatField()
    description = models.TextField(blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    is_24_hours = models.BooleanField(default=False)
    verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'incidents_safety_zone'
        indexes = [
            models.Index(fields=['latitude', 'longitude']),
            models.Index(fields=['zone_type']),
        ]

    def __str__(self):
        return f"{self.get_zone_type_display()} - {self.name}"


class AreaRiskScore(models.Model):
    """Calculated risk score for a geographic area (updated periodically)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Grid-based approach: divide Nigeria into cells
    grid_cell_lat = models.FloatField(help_text="Rounded latitude for grid cell")
    grid_cell_lng = models.FloatField(help_text="Rounded longitude for grid cell")
    state = models.CharField(max_length=50, blank=True)
    lga = models.CharField(max_length=100, blank=True)

    risk_score = models.FloatField(help_text="0.0 (safe) to 1.0 (extremely dangerous)")
    incident_count_7d = models.PositiveIntegerField(default=0, help_text="Incidents in last 7 days")
    incident_count_30d = models.PositiveIntegerField(default=0, help_text="Incidents in last 30 days")
    trend = models.CharField(max_length=10, choices=[
        ('increasing', 'Increasing'),
        ('stable', 'Stable'),
        ('decreasing', 'Decreasing'),
    ], default='stable')

    last_calculated = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'incidents_area_risk'
        unique_together = ['grid_cell_lat', 'grid_cell_lng']
        indexes = [
            models.Index(fields=['risk_score']),
            models.Index(fields=['state']),
        ]

    def __str__(self):
        return f"Risk {self.risk_score:.2f} at grid ({self.grid_cell_lat}, {self.grid_cell_lng})"
