from rest_framework import serializers
from config.security import sanitize_text
from .models import Campaign


class CampaignSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    share_url = serializers.SerializerMethodField()

    class Meta:
        model = Campaign
        fields = [
            'id', 'title', 'campaign_type', 'description', 'missing_person',
            'status', 'share_count', 'created_by', 'created_by_name', 'image_url',
            'hashtags', 'is_featured', 'is_active', 'share_url', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'share_count', 'created_by', 'created_at', 'updated_at']

    def get_share_url(self, obj):
        return f"https://guard9ja.com/campaign/{obj.id}"


class CreateCampaignSerializer(serializers.ModelSerializer):
    class Meta:
        model = Campaign
        fields = ['title', 'campaign_type', 'description', 'missing_person', 'status', 'image_url', 'hashtags', 'is_featured']

    def validate_title(self, value):
        return sanitize_text(value, max_length=200)

    def validate_description(self, value):
        return sanitize_text(value, max_length=2000)


class CampaignShareSerializer(serializers.Serializer):
    """Serializer for sharing a campaign."""
    platform = serializers.ChoiceField(choices=['whatsapp', 'twitter', 'facebook', 'telegram', 'copy_link', 'native'])
    share_method = serializers.ChoiceField(choices=['link', 'image', 'text'], default='link')
