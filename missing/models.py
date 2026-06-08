"""
Module 3: Missing Persons & Kidnapping Victim Tracker

Core features:
- Family registration of missing persons
- Public searchable database
- Sighting reports with matching
- Family support network
- Discreet negotiation tracking
"""
import uuid
from django.db import models
from django.conf import settings


class MissingPerson(models.Model):
    """A registered missing or kidnapped person."""

    GENDER_CHOICES = [
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    ]

    STATUS_CHOICES = [
        ('missing', 'Missing'),
        ('kidnapped', 'Kidnapped'),
        ('found_alive', 'Found Alive'),
        ('found_deceased', 'Found Deceased'),
        ('reunited', 'Reunited with Family'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Reporter (family member)
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reported_missing')
    reporter_relationship = models.CharField(max_length=50, help_text="e.g., Father, Sister, Spouse")

    # Missing person details
    full_name = models.CharField(max_length=255)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES)
    age = models.PositiveIntegerField(blank=True, null=True)
    age_approximate = models.BooleanField(default=False, help_text="Age is approximate")
    photo = models.ImageField(upload_to='missing_persons/', blank=True, null=True)
    height_cm = models.PositiveIntegerField(blank=True, null=True)
    weight_kg = models.PositiveIntegerField(blank=True, null=True)
    distinguishing_features = models.TextField(blank=True, help_text="Scars, tattoos, birthmarks, etc.")
    clothing_description = models.TextField(blank=True, help_text="What they were last seen wearing")
    health_conditions = models.TextField(blank=True, help_text="Medical conditions or disabilities")

    # Circumstances
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='missing')
    last_seen_location = models.TextField()
    last_seen_latitude = models.FloatField(blank=True, null=True)
    last_seen_longitude = models.FloatField(blank=True, null=True)
    last_seen_date = models.DateField()
    last_seen_time = models.TimeField(blank=True, null=True)
    circumstances = models.TextField(help_text="Description of how the person went missing")
    suspected_perpetrators = models.TextField(blank=True, help_text="Known or suspected group/individuals")

    # Contact for tips
    contact_phone = models.CharField(max_length=20, blank=True)
    contact_email = models.EmailField(blank=True)
    is_contact_public = models.BooleanField(default=True, help_text="Show contact info publicly")

    # Metadata
    state = models.CharField(max_length=50, blank=True)
    lga = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True, help_text="Still missing/being searched for")

    class Meta:
        db_table = 'missing_person'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'is_active']),
            models.Index(fields=['last_seen_latitude', 'last_seen_longitude']),
            models.Index(fields=['state', 'lga']),
            models.Index(fields=['-last_seen_date']),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.get_status_display()}) - {self.last_seen_date}"


class SightingReport(models.Model):
    """A reported sighting of a missing person."""

    CONFIDENCE_CHOICES = [
        ('low', 'Low - Might be them'),
        ('medium', 'Medium - Looks like them'),
        ('high', 'High - I\'m fairly sure'),
        ('certain', 'Certain - It\'s definitely them'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    missing_person = models.ForeignKey(MissingPerson, on_delete=models.CASCADE, related_name='sightings')

    # Reporter
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='sightings_reported'
    )
    is_anonymous = models.BooleanField(default=True)
    reporter_phone = models.CharField(max_length=20, blank=True)

    # Sighting details
    confidence = models.CharField(max_length=10, choices=CONFIDENCE_CHOICES, default='low')
    sighting_description = models.TextField()
    sighting_date = models.DateField()
    sighting_time = models.TimeField(blank=True, null=True)
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)
    location_description = models.TextField()
    direction_heading = models.CharField(max_length=100, blank=True, help_text="Direction they were heading")
    number_of_captors = models.PositiveIntegerField(blank=True, null=True, help_text="Number of people with them")
    captor_description = models.TextField(blank=True, help_text="Description of captors/escorts")
    vehicle_description = models.TextField(blank=True, help_text="Vehicle seen with them")
    photo = models.ImageField(upload_to='sighting_photos/', blank=True, null=True)

    # Follow-up
    has_been_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='verified_sightings'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'missing_sighting'
        ordering = ['-sighting_date', '-created_at']
        indexes = [
            models.Index(fields=['missing_person', '-sighting_date']),
            models.Index(fields=['latitude', 'longitude']),
        ]

    def __str__(self):
        return f"Sighting of {self.missing_person.full_name} on {self.sighting_date} ({self.confidence})"


class NegotiationLog(models.Model):
    """Discreet log of ransom/kidnapper communications (encrypted)."""

    COMMUNICATION_TYPE = [
        ('phone_call', 'Phone Call'),
        ('sms', 'SMS'),
        ('whatsapp', 'WhatsApp'),
        ('in_person', 'In Person'),
        ('intermediary', 'Through Intermediary'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    missing_person = models.ForeignKey(MissingPerson, on_delete=models.CASCADE, related_name='negotiation_logs')
    logged_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    communication_type = models.CharField(max_length=20, choices=COMMUNICATION_TYPE)
    contact_number = models.CharField(max_length=20, blank=True, help_text="Phone number of caller (if available)")
    date_time = models.DateTimeField()
    duration_minutes = models.PositiveIntegerField(blank=True, null=True)
    summary = models.TextField(help_text="Summary of the communication")
    ransom_amount = models.DecimalField(max_digits=15, decimal_places=2, blank=True, null=True)
    ransom_currency = models.CharField(max_length=10, default='NGN')
    voice_recording = models.FileField(upload_to='negotiation_recordings/', blank=True, null=True)

    # Pattern analysis fields
    caller_cell_tower = models.CharField(max_length=100, blank=True, help_text="Cell tower ID if available")
    call_direction = models.CharField(max_length=10, choices=[('incoming', 'Incoming'), ('outgoing', 'Outgoing')], default='incoming')

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'missing_negotiation_log'
        ordering = ['-date_time']
        verbose_name = 'Negotiation Log'
        verbose_name_plural = 'Negotiation Logs'

    def __str__(self):
        return f"Negotiation for {self.missing_person.full_name} on {self.date_time}"


class FamilySupportGroup(models.Model):
    """Support network connecting families of kidnapped/missing persons."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField()
    state = models.CharField(max_length=50, blank=True)
    is_private = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='created_groups')
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, through='GroupMembership', related_name='support_groups')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'missing_support_group'
        ordering = ['-created_at']

    def __str__(self):
        return self.name


class GroupMembership(models.Model):
    """Membership in a family support group."""
    ROLE_CHOICES = [
        ('admin', 'Admin'),
        ('moderator', 'Moderator'),
        ('member', 'Member'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    group = models.ForeignKey(FamilySupportGroup, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='member')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'missing_group_membership'
        unique_together = ['group', 'user']
