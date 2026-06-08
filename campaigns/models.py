import uuid
from django.db import models
from django.conf import settings
from config.security import sanitize_text, validate_coordinates


class Campaign(models.Model):
    """Campaign for missing persons and community safety advocacy."""
    CAMPAIGN_TYPES = [
        ('bring_back_our_children', 'Bring Back Our Children'),
        ('missing_person', 'Missing Person'),
        ('community_awareness', 'Community Awareness'),
        ('safety_campaign', 'Safety Campaign'),
        ('custom', 'Custom Campaign'),
    ]
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('active', 'Active'),
        ('paused', 'Paused'),
        ('completed', 'Completed'),
        ('closed', 'Closed'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200)
    campaign_type = models.CharField(max_length=30, choices=CAMPAIGN_TYPES, default='missing_person')
    description = models.TextField()
    missing_person = models.ForeignKey('missing.MissingPerson', on_delete=models.SET_NULL, null=True, blank=True, related_name='campaigns')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='draft')
    share_count = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='created_campaigns')
    image_url = models.URLField(blank=True, help_text='URL for campaign poster image')
    hashtags = models.JSONField(default=list, blank=True, help_text='List of campaign hashtags')
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_featured', '-created_at']
        indexes = [
            models.Index(fields=['status', 'is_active']),
            models.Index(fields=['campaign_type', 'status']),
            models.Index(fields=['is_featured', '-created_at']),
        ]

    def __str__(self):
        return f"{self.title} ({self.get_campaign_type_display()})"


class CampaignShare(models.Model):
    """Tracks individual shares of a campaign across platforms."""
    PLATFORM_CHOICES = [
        ('whatsapp', 'WhatsApp'),
        ('twitter', 'Twitter'),
        ('facebook', 'Facebook'),
        ('telegram', 'Telegram'),
        ('copy_link', 'Copy Link'),
        ('native', 'Native Share'),
    ]
    SHARE_METHOD_CHOICES = [
        ('link', 'Link'),
        ('image', 'Image'),
        ('text', 'Text'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name='shares')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='campaign_shares')
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    share_method = models.CharField(max_length=10, choices=SHARE_METHOD_CHOICES, default='link')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['campaign', '-created_at']),
            models.Index(fields=['platform']),
            models.Index(fields=['user', 'campaign']),
        ]

    def __str__(self):
        return f"Share of '{self.campaign.title}' via {self.get_platform_display()}"
