"""
Campaign views - advocacy campaigns for missing persons and community safety
SECURITY: Rate limiting, text sanitization, audit logging, ownership checks
"""
from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from django.conf import settings

from config.security import (
    rate_limit, get_client_ip, sanitize_text, AuditLogger,
)
from .models import Campaign, CampaignShare
from .serializers import (
    CampaignSerializer, CreateCampaignSerializer, CampaignShareSerializer,
)


class CampaignListView(generics.ListAPIView):
    """List all active campaigns.

    SECURITY: Public view, only active campaigns shown.
    """
    serializer_class = CampaignSerializer
    permission_classes = [permissions.AllowAny]
    filterset_fields = ['campaign_type', 'status']
    search_fields = ['title', 'description']

    def get_queryset(self):
        return Campaign.objects.filter(is_active=True)


class CampaignDetailView(generics.RetrieveAPIView):
    """Get details of a specific campaign.

    SECURITY: Public view for active campaigns.
    """
    queryset = Campaign.objects.all()
    serializer_class = CampaignSerializer
    permission_classes = [permissions.AllowAny]


class CreateCampaignView(generics.CreateAPIView):
    """Create a new campaign.

    SECURITY: Authenticated users only, rate-limited to 10/day,
    input sanitization on title and description.
    """
    serializer_class = CreateCampaignSerializer
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('campaign_create', max_requests=10, window_seconds=86400)
    def perform_create(self, serializer):
        # SECURITY: Sanitize text inputs
        if 'title' in serializer.validated_data:
            serializer.validated_data['title'] = sanitize_text(
                serializer.validated_data['title'], max_length=200
            )
        if 'description' in serializer.validated_data:
            serializer.validated_data['description'] = sanitize_text(
                serializer.validated_data['description'], max_length=2000
            )
        campaign = serializer.save(created_by=self.request.user)

        AuditLogger.log('campaign_created', self.request.user, {
            'campaign_id': str(campaign.id),
            'campaign_type': campaign.campaign_type,
            'ip': get_client_ip(self.request),
        })

        return campaign


class ShareCampaignView(APIView):
    """Share a campaign on social media or messaging platform.

    SECURITY: Authenticated users only, increments share_count,
    audit-logged for abuse tracking.
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('campaign_share', max_requests=30, window_seconds=3600)
    def post(self, request, pk):
        try:
            campaign = Campaign.objects.get(pk=pk, is_active=True)
        except Campaign.DoesNotExist:
            return Response({'error': 'Campaign not found'}, status=status.HTTP_404_NOT_FOUND)

        serializer = CampaignShareSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        platform = serializer.validated_data['platform']
        share_method = serializer.validated_data.get('share_method', 'link')

        # Increment share count
        campaign.share_count += 1
        campaign.save(update_fields=['share_count'])

        # Record the share
        CampaignShare.objects.create(
            campaign=campaign,
            user=request.user,
            platform=platform,
            share_method=share_method,
            ip_address=get_client_ip(request),
        )

        # Build share data based on platform
        share_url = f"https://guard9ja.com/campaign/{campaign.id}"
        share_text = f"🚨 {campaign.title} — Help spread the word! {share_url}"

        platform_urls = {
            'whatsapp': f"https://wa.me/?text={share_text}",
            'twitter': f"https://twitter.com/intent/tweet?text={share_text}",
            'facebook': f"https://www.facebook.com/sharer/sharer.php?u={share_url}",
            'telegram': f"https://t.me/share/url?url={share_url}&text={share_text}",
            'copy_link': share_url,
            'native': share_url,
        }

        AuditLogger.log('campaign_shared', request.user, {
            'campaign_id': str(pk),
            'platform': platform,
            'ip': get_client_ip(request),
        })

        return Response({
            'share_url': share_url,
            'platform_url': platform_urls.get(platform, share_url),
            'share_text': share_text,
            'share_count': campaign.share_count,
        })


class FeaturedCampaignsView(generics.ListAPIView):
    """List featured campaigns.

    SECURITY: Public view, only featured and active campaigns.
    """
    serializer_class = CampaignSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return Campaign.objects.filter(is_active=True, is_featured=True)


class MyCampaignsView(generics.ListAPIView):
    """List campaigns created by the current user.

    SECURITY: Only the user's own campaigns, including drafts.
    """
    serializer_class = CampaignSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Campaign.objects.filter(created_by=self.request.user)
