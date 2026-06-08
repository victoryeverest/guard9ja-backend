from django.contrib import admin
from .models import Campaign, CampaignShare


@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):
    list_display = ['title', 'campaign_type', 'status', 'created_by', 'is_featured', 'is_active', 'share_count', 'created_at']
    list_filter = ['campaign_type', 'status', 'is_featured', 'is_active']
    search_fields = ['title', 'description']
    readonly_fields = ['id', 'share_count', 'created_at', 'updated_at']
    date_hierarchy = 'created_at'


@admin.register(CampaignShare)
class CampaignShareAdmin(admin.ModelAdmin):
    list_display = ['campaign', 'user', 'platform', 'share_method', 'ip_address', 'created_at']
    list_filter = ['platform', 'share_method', 'created_at']
    search_fields = ['campaign__title']
    readonly_fields = ['id', 'created_at']
    date_hierarchy = 'created_at'
    raw_id_fields = ['campaign', 'user']
