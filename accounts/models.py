"""
Custom User model for Guard9ja
Supports multiple roles: citizen, volunteer, security_agent, admin
"""
from django.contrib.auth.models import AbstractUser
from django.db import models
import uuid


class User(AbstractUser):
    """Extended user model with phone number, location, and role support."""

    ROLE_CHOICES = [
        ('citizen', 'Citizen'),
        ('volunteer', 'Volunteer'),
        ('security_agent', 'Security Agent'),
        ('admin', 'Administrator'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone_number = models.CharField(max_length=20, blank=True, null=True, unique=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='citizen')
    state = models.CharField(max_length=50, blank=True, help_text="Nigerian state of residence")
    lga = models.CharField(max_length=100, blank=True, help_text="Local Government Area")
    community_name = models.CharField(max_length=200, blank=True)
    profile_image = models.ImageField(upload_to='profiles/', blank=True, null=True)
    is_verified = models.BooleanField(default=False)
    emergency_contacts = models.JSONField(default=list, blank=True, help_text="List of emergency contact phone numbers")
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)
    last_location_update = models.DateTimeField(blank=True, null=True)
    device_token = models.CharField(max_length=255, blank=True, help_text="FCM/APNs push notification token")
    is_discreet_mode = models.BooleanField(default=False, help_text="Hide app icon, use disguised notifications")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Override related_name clashes
    groups = models.ManyToManyField(
        'auth.Group',
        verbose_name='groups',
        blank=True,
        help_text='The groups this user belongs to.',
        related_name='guardian_users',
        related_query_name='guardian_user',
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        verbose_name='user permissions',
        blank=True,
        help_text='Specific permissions for this user.',
        related_name='guardian_users',
        related_query_name='guardian_user',
    )

    class Meta:
        db_table = 'accounts_user'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.role})"

    @property
    def full_name(self):
        return self.get_full_name() or self.username

    @property
    def location_point(self):
        if self.latitude and self.longitude:
            return (self.latitude, self.longitude)
        return None
