"""
Module 5: Community Watch Coordination

Core features:
- Community creation and management
- Patrol shift scheduling
- Instant group alert system
- Evidence documentation
- Inter-community communication
- Drone coordination
"""
import uuid
from django.db import models
from django.conf import settings


class Community(models.Model):
    """A community watch group."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    state = models.CharField(max_length=50)
    lga = models.CharField(max_length=100)
    community_location = models.CharField(max_length=255, help_text="Village/town/area name")

    # Geographic boundary (approximate center + radius)
    center_latitude = models.FloatField()
    center_longitude = models.FloatField()
    coverage_radius_km = models.FloatField(default=5.0)

    # Leadership
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='created_communities')
    leaders = models.ManyToManyField(settings.AUTH_USER_MODEL, through='CommunityLeadership', related_name='led_communities')
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, through='CommunityMembership', related_name='watch_communities')

    # Settings
    is_active = models.BooleanField(default=True)
    is_verified = models.BooleanField(default=False, help_text="Verified by platform admins")
    max_members = models.PositiveIntegerField(default=200)
    has_drone = models.BooleanField(default=False)
    has_walkie_talkies = models.BooleanField(default=False)
    has_vigilante_group = models.BooleanField(default=False)

    # Stats
    total_patrols = models.PositiveIntegerField(default=0)
    total_incidents_reported = models.PositiveIntegerField(default=0)
    total_alerts_sent = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'community_group'
        ordering = ['-created_at']
        verbose_name_plural = 'communities'

    def __str__(self):
        return f"{self.name} ({self.community_location}, {self.state})"


class CommunityMembership(models.Model):
    """Membership in a community watch group."""
    ROLE_CHOICES = [
        ('member', 'Member'),
        ('patrol', 'Patrol Volunteer'),
        ('coordinator', 'Coordinator'),
        ('admin', 'Admin'),
    ]

    STATUS_CHOICES = [
        ('pending', 'Pending Approval'),
        ('active', 'Active'),
        ('suspended', 'Suspended'),
        ('left', 'Left Community'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    community = models.ForeignKey(Community, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='member')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    phone_number = models.CharField(max_length=20, blank=True)
    can_receive_alerts = models.BooleanField(default=True)
    can_patrol = models.BooleanField(default=False)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'community_membership'
        unique_together = ['community', 'user']


class CommunityLeadership(models.Model):
    """Leadership positions in a community."""
    POSITION_CHOICES = [
        ('chairman', 'Chairman'),
        ('secretary', 'Secretary'),
        ('patrol_lead', 'Patrol Lead'),
        ('intelligence_lead', 'Intelligence Lead'),
        ('drone_operator', 'Drone Operator'),
        ('communication_lead', 'Communication Lead'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    community = models.ForeignKey(Community, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    position = models.CharField(max_length=25, choices=POSITION_CHOICES)
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'community_leadership'
        unique_together = ['community', 'position']


class PatrolShift(models.Model):
    """A scheduled patrol shift."""

    STATUS_CHOICES = [
        ('scheduled', 'Scheduled'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='patrol_shifts')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    # Schedule
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='scheduled')

    # Patrol details
    patrol_area = models.TextField(blank=True, help_text="Description of patrol coverage area")
    patrol_route = models.JSONField(default=list, blank=True, help_text="List of [lat, lng] waypoints")
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, through='PatrolAssignment', related_name='patrol_shifts')

    # Checkpoints
    checkpoints = models.JSONField(default=list, blank=True, help_text="List of checkpoint locations to visit")

    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'community_patrol_shift'
        ordering = ['-start_time']

    def __str__(self):
        return f"Patrol: {self.community.name} - {self.start_time.date()}"


class PatrolAssignment(models.Model):
    """Assignment of a member to a patrol shift."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shift = models.ForeignKey(PatrolShift, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    is_lead = models.BooleanField(default=False)
    assigned_at = models.DateTimeField(auto_now_add=True)
    checked_in = models.BooleanField(default=False)
    checked_in_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'community_patrol_assignment'
        unique_together = ['shift', 'user']


class PatrolLog(models.Model):
    """Log entry during a patrol (observations, incidents)."""

    LOG_TYPE_CHOICES = [
        ('checkpoint', 'Checkpoint Visited'),
        ('observation', 'Observation'),
        ('incident', 'Incident Encountered'),
        ('suspicious', 'Suspicious Activity'),
        ('all_clear', 'All Clear'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shift = models.ForeignKey(PatrolShift, on_delete=models.CASCADE, related_name='logs')
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    log_type = models.CharField(max_length=20, choices=LOG_TYPE_CHOICES)
    description = models.TextField()
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)
    photo = models.ImageField(upload_to='patrol_logs/', blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'community_patrol_log'
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.log_type}: {self.shift} - {self.timestamp}"


class CommunityAlert(models.Model):
    """An alert sent within a community watch group."""

    PRIORITY_CHOICES = [
        ('info', 'Informational'),
        ('caution', 'Caution'),
        ('warning', 'Warning - Suspicious Activity'),
        ('danger', 'DANGER - Active Threat'),
        ('immediate', 'IMMEDIATE - Attack In Progress'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='alerts')
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    priority = models.CharField(max_length=15, choices=PRIORITY_CHOICES, default='warning')
    title = models.CharField(max_length=255)
    message = models.TextField()
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)

    # Alert propagation
    also_notify_neighboring = models.BooleanField(default=False, help_text="Send to neighboring communities too")
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'community_alert'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['community', '-created_at']),
            models.Index(fields=['is_active', 'priority']),
        ]

    def __str__(self):
        return f"[{self.priority}] {self.title} - {self.community.name}"


class InterCommunityMessage(models.Model):
    """Messages between neighboring communities."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender_community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='sent_messages')
    recipient_community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='received_messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    subject = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'community_inter_message'
        ordering = ['-sent_at']

    def __str__(self):
        return f"From {self.sender_community.name} to {self.recipient_community.name}: {self.subject}"


class EvidenceDocument(models.Model):
    """Documented evidence of incidents for potential legal action."""

    EVIDENCE_TYPE = [
        ('photo', 'Photograph'),
        ('video', 'Video Recording'),
        ('audio', 'Audio Recording'),
        ('written', 'Written Testimony'),
        ('physical', 'Physical Evidence Description'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='evidence')
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    title = models.CharField(max_length=255)
    description = models.TextField()
    evidence_type = models.CharField(max_length=15, choices=EVIDENCE_TYPE)
    file = models.FileField(upload_to='evidence/', blank=True, null=True)
    incident_date = models.DateField()
    location_description = models.TextField()
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)

    is_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='verified_evidence'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'community_evidence'
        ordering = ['-created_at']

    def __str__(self):
        return f"Evidence: {self.title} ({self.evidence_type})"
