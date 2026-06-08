"""
Module 1: Emergency SOS & Distress System

Core features:
- SOS alerts with live GPS tracking
- Audio recording uploads
- Check-in timer system
- Alert dispatching to emergency contacts & nearby users
"""
import uuid
from django.db import models
from django.conf import settings


class SOSAlert(models.Model):
    """An emergency distress signal triggered by a user."""

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('responding', 'Responding'),
        ('resolved', 'Resolved'),
        ('false_alarm', 'False Alarm'),
    ]

    TRIGGER_CHOICES = [
        ('button', 'Panic Button'),
        ('check_in_expired', 'Check-In Expired'),
        ('shake', 'Device Shake'),
        ('voice', 'Voice Command'),
        ('ussd', 'USSD Code'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sos_alerts')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    trigger_method = models.CharField(max_length=20, choices=TRIGGER_CHOICES, default='button')

    # Location at time of alert
    latitude = models.FloatField()
    longitude = models.FloatField()
    accuracy_meters = models.FloatField(blank=True, null=True)
    location_description = models.TextField(blank=True, help_text="Auto-reverse-geocoded or manual description")

    # Route info (if traveling)
    route_name = models.CharField(max_length=255, blank=True)
    destination = models.CharField(max_length=255, blank=True)
    estimated_arrival = models.DateTimeField(blank=True, null=True)

    # Audio recording
    audio_recording = models.FileField(upload_to='sos_audio/', blank=True, null=True)
    is_recording = models.BooleanField(default=False)

    # Timestamps
    triggered_at = models.DateTimeField(auto_now_add=True)
    acknowledged_at = models.DateTimeField(blank=True, null=True)
    resolved_at = models.DateTimeField(blank=True, null=True)

    # Resolution
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='resolved_sos_alerts'
    )
    resolution_notes = models.TextField(blank=True)

    class Meta:
        db_table = 'sos_alert'
        ordering = ['-triggered_at']
        indexes = [
            models.Index(fields=['status', '-triggered_at']),
            models.Index(fields=['latitude', 'longitude']),
        ]

    def __str__(self):
        return f"SOS Alert {self.id} - {self.user.username} - {self.status}"


class SOSLocationUpdate(models.Model):
    """Real-time location updates during an active SOS alert."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    alert = models.ForeignKey(SOSAlert, on_delete=models.CASCADE, related_name='location_updates')
    latitude = models.FloatField()
    longitude = models.FloatField()
    accuracy_meters = models.FloatField(blank=True, null=True)
    speed_mps = models.FloatField(blank=True, null=True, help_text="Speed in meters per second")
    heading = models.FloatField(blank=True, null=True, help_text="Direction in degrees")
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'sos_location_update'
        ordering = ['timestamp']
        indexes = [
            models.Index(fields=['alert', 'timestamp']),
        ]

    def __str__(self):
        return f"Location update for {self.alert.id} at ({self.latitude}, {self.longitude})"


class CheckIn(models.Model):
    """Periodic check-in system for users traveling through dangerous areas."""

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('checked_in', 'Checked In'),
        ('expired', 'Expired'),
        ('sos_triggered', 'SOS Triggered'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='check_ins')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    # Travel details
    route_name = models.CharField(max_length=255, blank=True)
    origin_latitude = models.FloatField()
    origin_longitude = models.FloatField()
    destination = models.CharField(max_length=255)
    estimated_travel_minutes = models.PositiveIntegerField()

    # Check-in schedule
    next_check_in_at = models.DateTimeField()
    last_checked_in_at = models.DateTimeField(blank=True, null=True)

    # Emergency contacts to notify if check-in expires
    notify_contacts = models.JSONField(default=list, blank=True)

    # If SOS was triggered from this check-in
    sos_alert = models.OneToOneField(
        SOSAlert, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='source_check_in'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'sos_check_in'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['next_check_in_at']),
        ]

    def __str__(self):
        return f"CheckIn {self.user.username} → {self.destination} ({self.status})"


class SOSNotificationLog(models.Model):
    """Log of all notifications sent for an SOS alert."""

    CHANNEL_CHOICES = [
        ('sms', 'SMS'),
        ('push', 'Push Notification'),
        ('email', 'Email'),
        ('ussd', 'USSD'),
        ('nearby', 'Nearby User Alert'),
    ]

    STATUS_CHOICES = [
        ('sent', 'Sent'),
        ('delivered', 'Delivered'),
        ('failed', 'Failed'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    alert = models.ForeignKey(SOSAlert, on_delete=models.CASCADE, related_name='notification_logs')
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES)
    recipient = models.CharField(max_length=255, help_text="Phone number, email, or user ID")
    message = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='sent')
    sent_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(blank=True, null=True)
    error_message = models.TextField(blank=True)

    class Meta:
        db_table = 'sos_notification_log'
        ordering = ['-sent_at']

    def __str__(self):
        return f"Notification to {self.recipient} via {self.channel} - {self.status}"
