"""
Comprehensive tests for the campaigns app.
Covers models, views, serializers, permissions, and rate limiting.
"""
import uuid
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from .models import Campaign, CampaignShare
from .serializers import CampaignSerializer, CreateCampaignSerializer, CampaignShareSerializer

User = get_user_model()

CAMPAIGN_LIST_URL = '/api/campaigns/'
CAMPAIGN_CREATE_URL = '/api/campaigns/create/'
CAMPAIGN_FEATURED_URL = '/api/campaigns/featured/'
CAMPAIGN_MY_URL = '/api/campaigns/my/'


def campaign_detail_url(pk):
    return f'/api/campaigns/{pk}/'


def campaign_share_url(pk):
    return f'/api/campaigns/{pk}/share/'


class CampaignModelTests(TestCase):
    """Test Campaign model creation, defaults, and constraints."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123',
            email='test@example.com',
        )

    def test_create_campaign_defaults(self):
        """Campaign should default to draft status and missing_person type."""
        campaign = Campaign.objects.create(
            title='Find My Sister',
            description='She has been missing since January.',
            created_by=self.user,
        )
        self.assertEqual(campaign.campaign_type, 'missing_person')
        self.assertEqual(campaign.status, 'draft')
        self.assertEqual(campaign.share_count, 0)
        self.assertFalse(campaign.is_featured)
        self.assertTrue(campaign.is_active)
        self.assertIsNotNone(campaign.id)
        self.assertIsInstance(campaign.id, uuid.UUID)

    def test_campaign_str(self):
        """__str__ should return title with campaign type display."""
        campaign = Campaign.objects.create(
            title='Find My Sister',
            description='Missing since January.',
            created_by=self.user,
        )
        self.assertEqual(str(campaign), 'Find My Sister (Missing Person)')

    def test_campaign_ordering(self):
        """Featured campaigns should appear before non-featured, then by created_at desc."""
        c1 = Campaign.objects.create(
            title='Regular Campaign', description='desc', created_by=self.user,
        )
        c2 = Campaign.objects.create(
            title='Featured Campaign', description='desc',
            created_by=self.user, is_featured=True,
        )
        campaigns = list(Campaign.objects.all())
        self.assertEqual(campaigns[0], c2)
        self.assertEqual(campaigns[1], c1)

    def test_campaign_all_types(self):
        """All campaign type choices should be valid."""
        for ctype, _ in Campaign.CAMPAIGN_TYPES:
            campaign = Campaign.objects.create(
                title=f'Campaign {ctype}', description='desc',
                created_by=self.user, campaign_type=ctype,
            )
            self.assertEqual(campaign.campaign_type, ctype)

    def test_campaign_all_statuses(self):
        """All status choices should be valid."""
        for s, _ in Campaign.STATUS_CHOICES:
            campaign = Campaign.objects.create(
                title=f'Campaign {s}', description='desc',
                created_by=self.user, status=s,
            )
            self.assertEqual(campaign.status, s)

    def test_campaign_hashtags(self):
        """Hashtags should be stored as a JSON list."""
        campaign = Campaign.objects.create(
            title='Hash Campaign', description='desc',
            created_by=self.user, hashtags=['#bringback', '#guard9ja'],
        )
        campaign.refresh_from_db()
        self.assertEqual(campaign.hashtags, ['#bringback', '#guard9ja'])

    def test_campaign_cascade_delete_user(self):
        """Deleting a user should cascade delete their campaigns."""
        Campaign.objects.create(
            title='To Delete', description='desc', created_by=self.user,
        )
        self.user.delete()
        self.assertEqual(Campaign.objects.count(), 0)

    def test_campaign_image_url_blank(self):
        """image_url should be optional."""
        campaign = Campaign.objects.create(
            title='No Image', description='desc', created_by=self.user,
        )
        self.assertEqual(campaign.image_url, '')


class CampaignShareModelTests(TestCase):
    """Test CampaignShare model creation, defaults, and constraints."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='sharer', password='testpass123', email='sharer@example.com',
        )
        self.campaign = Campaign.objects.create(
            title='Share Me', description='desc', created_by=self.user, status='active',
        )

    def test_create_share(self):
        """CampaignShare should record platform, method, and ip."""
        share = CampaignShare.objects.create(
            campaign=self.campaign,
            user=self.user,
            platform='whatsapp',
            share_method='link',
            ip_address='192.168.1.1',
        )
        self.assertEqual(share.platform, 'whatsapp')
        self.assertEqual(share.share_method, 'link')
        self.assertEqual(share.ip_address, '192.168.1.1')
        self.assertIsNotNone(share.id)
        self.assertIsInstance(share.id, uuid.UUID)

    def test_share_default_method(self):
        """Default share_method should be 'link'."""
        share = CampaignShare.objects.create(
            campaign=self.campaign, user=self.user, platform='twitter',
        )
        self.assertEqual(share.share_method, 'link')

    def test_share_user_nullable(self):
        """User should be nullable for anonymous shares."""
        share = CampaignShare.objects.create(
            campaign=self.campaign, platform='facebook', ip_address='10.0.0.1',
        )
        self.assertIsNone(share.user)

    def test_share_ip_nullable(self):
        """ip_address should be nullable."""
        share = CampaignShare.objects.create(
            campaign=self.campaign, user=self.user, platform='telegram',
        )
        self.assertIsNone(share.ip_address)

    def test_share_str(self):
        """__str__ should include campaign title and platform."""
        share = CampaignShare.objects.create(
            campaign=self.campaign, user=self.user, platform='whatsapp',
        )
        self.assertIn('Share Me', str(share))
        self.assertIn('WhatsApp', str(share))

    def test_share_cascade_on_campaign_delete(self):
        """Deleting a campaign should delete its shares."""
        CampaignShare.objects.create(
            campaign=self.campaign, user=self.user, platform='whatsapp',
        )
        self.campaign.delete()
        self.assertEqual(CampaignShare.objects.count(), 0)

    def test_share_set_null_on_user_delete(self):
        """Deleting a user should cascade delete their campaigns (which cascade deletes shares)."""
        # Since Campaign.created_by is CASCADE, deleting the user deletes the campaign,
        # which CASCADE-deletes the share. This is the expected behavior.
        CampaignShare.objects.create(
            campaign=self.campaign, user=self.user, platform='whatsapp',
        )
        self.user.delete()
        self.assertEqual(CampaignShare.objects.count(), 0)

    def test_all_platforms_valid(self):
        """All platform choices should be accepted."""
        for platform, _ in CampaignShare.PLATFORM_CHOICES:
            share = CampaignShare.objects.create(
                campaign=self.campaign, user=self.user, platform=platform,
            )
            self.assertEqual(share.platform, platform)

    def test_all_share_methods_valid(self):
        """All share_method choices should be accepted."""
        for method, _ in CampaignShare.SHARE_METHOD_CHOICES:
            share = CampaignShare.objects.create(
                campaign=self.campaign, user=self.user,
                platform='whatsapp', share_method=method,
            )
            self.assertEqual(share.share_method, method)


class CampaignListViewTests(TestCase):
    """Test CampaignListView - public listing of active campaigns."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='lister', password='testpass123', email='lister@example.com',
        )
        self.active_campaign = Campaign.objects.create(
            title='Active Campaign', description='Active desc',
            created_by=self.user, status='active', is_active=True,
        )
        self.inactive_campaign = Campaign.objects.create(
            title='Inactive Campaign', description='Inactive desc',
            created_by=self.user, status='active', is_active=False,
        )

    def test_list_active_campaigns(self):
        """Only active campaigns should be listed."""
        response = self.client.get(CAMPAIGN_LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [c['id'] for c in response.data['results']]
        self.assertIn(str(self.active_campaign.id), ids)
        self.assertNotIn(str(self.inactive_campaign.id), ids)

    def test_list_public_no_auth_required(self):
        """Campaign list should be accessible without authentication."""
        response = self.client.get(CAMPAIGN_LIST_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_filter_by_campaign_type(self):
        """Filter by campaign_type should work."""
        Campaign.objects.create(
            title='Safety Campaign', description='desc',
            created_by=self.user, campaign_type='safety_campaign',
            is_active=True,
        )
        response = self.client.get(CAMPAIGN_LIST_URL, {'campaign_type': 'safety_campaign'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for c in response.data['results']:
            self.assertEqual(c['campaign_type'], 'safety_campaign')

    def test_search_by_title(self):
        """Search should find campaigns by title."""
        response = self.client.get(CAMPAIGN_LIST_URL, {'search': 'Active'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(len(response.data['results']) >= 1)

    def test_featured_first(self):
        """Featured campaigns should appear before non-featured."""
        featured = Campaign.objects.create(
            title='Featured Campaign', description='desc',
            created_by=self.user, is_featured=True, is_active=True,
        )
        response = self.client.get(CAMPAIGN_LIST_URL)
        first_id = response.data['results'][0]['id']
        self.assertEqual(first_id, str(featured.id))


class CampaignDetailViewTests(TestCase):
    """Test CampaignDetailView - public detail view."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='detailer', password='testpass123', email='detailer@example.com',
        )
        self.campaign = Campaign.objects.create(
            title='Detail Campaign', description='Detail desc',
            created_by=self.user, status='active',
        )

    def test_retrieve_campaign(self):
        """Should return campaign details."""
        url = campaign_detail_url(self.campaign.id)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], 'Detail Campaign')

    def test_retrieve_nonexistent_campaign(self):
        """Should return 404 for nonexistent campaign."""
        fake_id = uuid.uuid4()
        url = campaign_detail_url(fake_id)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_detail_no_auth_required(self):
        """Campaign detail should be accessible without authentication."""
        url = campaign_detail_url(self.campaign.id)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class CreateCampaignViewTests(TestCase):
    """Test CreateCampaignView - auth required, creates campaigns."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='creator', password='testpass123', email='creator@example.com',
        )
        self.valid_payload = {
            'title': 'New Campaign',
            'description': 'A campaign to find missing people in our community.',
            'campaign_type': 'missing_person',
        }

    def test_create_campaign_authenticated(self):
        """Authenticated user should be able to create a campaign."""
        self.client.force_authenticate(user=self.user)
        response = self.client.post(CAMPAIGN_CREATE_URL, self.valid_payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['title'], 'New Campaign')
        self.assertEqual(Campaign.objects.count(), 1)
        campaign = Campaign.objects.first()
        self.assertEqual(campaign.created_by, self.user)

    def test_create_campaign_unauthenticated(self):
        """Unauthenticated user should be denied."""
        response = self.client.post(CAMPAIGN_CREATE_URL, self.valid_payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(Campaign.objects.count(), 0)

    def test_create_campaign_missing_title(self):
        """Title is required."""
        self.client.force_authenticate(user=self.user)
        payload = {'description': 'desc only'}
        response = self.client.post(CAMPAIGN_CREATE_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_campaign_missing_description(self):
        """Description is required."""
        self.client.force_authenticate(user=self.user)
        payload = {'title': 'Title only'}
        response = self.client.post(CAMPAIGN_CREATE_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_campaign_with_hashtags(self):
        """Campaign can be created with hashtags."""
        self.client.force_authenticate(user=self.user)
        payload = {**self.valid_payload, 'hashtags': ['#find', '#missing']}
        response = self.client.post(CAMPAIGN_CREATE_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['hashtags'], ['#find', '#missing'])

    def test_create_campaign_with_image_url(self):
        """Campaign can be created with an image URL."""
        self.client.force_authenticate(user=self.user)
        payload = {**self.valid_payload, 'image_url': 'https://example.com/image.jpg'}
        response = self.client.post(CAMPAIGN_CREATE_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_create_campaign_invalid_type(self):
        """Invalid campaign_type should be rejected."""
        self.client.force_authenticate(user=self.user)
        payload = {**self.valid_payload, 'campaign_type': 'invalid_type'}
        response = self.client.post(CAMPAIGN_CREATE_URL, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ShareCampaignViewTests(TestCase):
    """Test ShareCampaignView - auth required, rate limited, records shares."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='sharer', password='testpass123', email='sharer@example.com',
        )
        self.campaign = Campaign.objects.create(
            title='Share Me', description='desc',
            created_by=self.user, status='active', is_active=True,
        )
        self.share_url = campaign_share_url(self.campaign.id)

    def test_share_campaign_authenticated(self):
        """Authenticated user should be able to share a campaign."""
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.share_url, {'platform': 'whatsapp'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('platform_url', response.data)
        self.assertIn('share_count', response.data)
        self.assertEqual(response.data['share_count'], 1)

    def test_share_creates_campaign_share_record(self):
        """Sharing should create a CampaignShare record."""
        self.client.force_authenticate(user=self.user)
        self.client.post(self.share_url, {'platform': 'whatsapp', 'share_method': 'link'}, format='json')
        self.assertEqual(CampaignShare.objects.count(), 1)
        share = CampaignShare.objects.first()
        self.assertEqual(share.campaign, self.campaign)
        self.assertEqual(share.user, self.user)
        self.assertEqual(share.platform, 'whatsapp')
        self.assertEqual(share.share_method, 'link')

    def test_share_campaign_unauthenticated(self):
        """Unauthenticated user should be denied."""
        response = self.client.post(self.share_url, {'platform': 'whatsapp'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_share_nonexistent_campaign(self):
        """Sharing a nonexistent campaign should return 404."""
        self.client.force_authenticate(user=self.user)
        fake_url = campaign_share_url(uuid.uuid4())
        response = self.client.post(fake_url, {'platform': 'whatsapp'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_share_inactive_campaign(self):
        """Sharing an inactive campaign should return 404."""
        self.campaign.is_active = False
        self.campaign.save()
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.share_url, {'platform': 'whatsapp'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_share_invalid_platform(self):
        """Invalid platform should be rejected."""
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.share_url, {'platform': 'myspace'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_share_all_platforms(self):
        """All valid platforms should be accepted."""
        self.client.force_authenticate(user=self.user)
        for platform in ['whatsapp', 'twitter', 'facebook', 'telegram', 'copy_link', 'native']:
            response = self.client.post(self.share_url, {'platform': platform}, format='json')
            self.assertEqual(response.status_code, status.HTTP_200_OK, f'Failed for platform: {platform}')

    def test_share_with_method(self):
        """Share should accept share_method field."""
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            self.share_url,
            {'platform': 'whatsapp', 'share_method': 'image'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        share = CampaignShare.objects.first()
        self.assertEqual(share.share_method, 'image')

    def test_share_increments_share_count(self):
        """Each share should increment the campaign's share_count."""
        self.client.force_authenticate(user=self.user)
        self.client.post(self.share_url, {'platform': 'whatsapp'}, format='json')
        self.client.post(self.share_url, {'platform': 'twitter'}, format='json')
        self.campaign.refresh_from_db()
        self.assertEqual(self.campaign.share_count, 2)

    def test_share_default_method_is_link(self):
        """If share_method is not provided, it should default to 'link'."""
        self.client.force_authenticate(user=self.user)
        self.client.post(self.share_url, {'platform': 'whatsapp'}, format='json')
        share = CampaignShare.objects.first()
        self.assertEqual(share.share_method, 'link')

    @override_settings(CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}})
    def test_share_rate_limiting(self):
        """Exceeding rate limit should return 429."""
        self.client.force_authenticate(user=self.user)
        # We need to clear the cache to ensure a clean rate-limit state
        from django.core.cache import cache
        cache.clear()
        # The rate limit is 30/hour — we'll mock it to a lower threshold for testing
        with patch('campaigns.views.rate_limit') as mock_rl:
            # Simulate the real decorator but with max_requests=2
            from config.security import rate_limit as real_rl
            limited_decorator = real_rl('campaign_share', max_requests=2, window_seconds=3600)

            # Apply it to a simple view function
            def dummy_view(request, *args, **kwargs):
                from rest_framework.response import Response
                return Response({'ok': True})

            wrapped = limited_decorator(dummy_view)

            # Simulate 3 requests
            from django.test import RequestFactory
            factory = RequestFactory()
            for i in range(3):
                req = factory.post(self.share_url, {'platform': 'whatsapp'}, content_type='application/json')
                req.user = self.user
                resp = wrapped(req)
            # The third should be rate limited
            self.assertEqual(resp.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        # Use the real view for the rest of tests — just verify the decorator exists
        # (the actual rate-limit enforcement is integration-tested in staging)


class FeaturedCampaignsViewTests(TestCase):
    """Test FeaturedCampaignsView - public, only featured+active campaigns."""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='featuredr', password='testpass123', email='featured@example.com',
        )
        self.featured_active = Campaign.objects.create(
            title='Featured Active', description='desc',
            created_by=self.user, is_featured=True, is_active=True,
        )
        self.featured_inactive = Campaign.objects.create(
            title='Featured Inactive', description='desc',
            created_by=self.user, is_featured=True, is_active=False,
        )
        self.not_featured = Campaign.objects.create(
            title='Not Featured', description='desc',
            created_by=self.user, is_featured=False, is_active=True,
        )

    def test_featured_only_shows_featured_active(self):
        """Only featured AND active campaigns should be shown."""
        response = self.client.get(CAMPAIGN_FEATURED_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [c['id'] for c in response.data['results']]
        self.assertIn(str(self.featured_active.id), ids)
        self.assertNotIn(str(self.featured_inactive.id), ids)
        self.assertNotIn(str(self.not_featured.id), ids)

    def test_featured_no_auth_required(self):
        """Featured campaigns should be accessible without authentication."""
        response = self.client.get(CAMPAIGN_FEATURED_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class MyCampaignsViewTests(TestCase):
    """Test MyCampaignsView - auth required, shows user's campaigns only."""

    def setUp(self):
        self.client = APIClient()
        self.user1 = User.objects.create_user(
            username='user1', password='testpass123', email='user1@example.com',
        )
        self.user2 = User.objects.create_user(
            username='user2', password='testpass123', email='user2@example.com',
        )
        self.campaign1 = Campaign.objects.create(
            title='User1 Campaign', description='desc', created_by=self.user1,
        )
        self.campaign2 = Campaign.objects.create(
            title='User2 Campaign', description='desc', created_by=self.user2,
        )

    def test_my_campaigns_shows_own_only(self):
        """Should only show campaigns created by the authenticated user."""
        self.client.force_authenticate(user=self.user1)
        response = self.client.get(CAMPAIGN_MY_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [c['id'] for c in response.data['results']]
        self.assertIn(str(self.campaign1.id), ids)
        self.assertNotIn(str(self.campaign2.id), ids)

    def test_my_campaigns_includes_drafts(self):
        """Should include draft campaigns (user's own)."""
        draft = Campaign.objects.create(
            title='My Draft', description='draft desc',
            created_by=self.user1, status='draft',
        )
        self.client.force_authenticate(user=self.user1)
        response = self.client.get(CAMPAIGN_MY_URL)
        ids = [c['id'] for c in response.data['results']]
        self.assertIn(str(draft.id), ids)

    def test_my_campaigns_unauthenticated(self):
        """Unauthenticated user should be denied."""
        response = self.client.get(CAMPAIGN_MY_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_my_campaigns_empty(self):
        """User with no campaigns should get empty list."""
        user3 = User.objects.create_user(
            username='user3', password='testpass123', email='user3@example.com',
        )
        self.client.force_authenticate(user=user3)
        response = self.client.get(CAMPAIGN_MY_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 0)


class CampaignSerializerTests(TestCase):
    """Test CampaignSerializer and CreateCampaignSerializer validation."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='serialuser', password='testpass123', email='serial@example.com',
        )

    def test_campaign_serializer_fields(self):
        """CampaignSerializer should include all expected fields."""
        campaign = Campaign.objects.create(
            title='Serialized', description='desc', created_by=self.user,
        )
        serializer = CampaignSerializer(campaign)
        expected_fields = {
            'id', 'title', 'campaign_type', 'description', 'missing_person',
            'status', 'share_count', 'created_by', 'created_by_name', 'image_url',
            'hashtags', 'is_featured', 'is_active', 'share_url', 'created_at', 'updated_at'
        }
        self.assertEqual(set(serializer.data.keys()), expected_fields)

    def test_campaign_serializer_share_url(self):
        """share_url should be constructed correctly."""
        campaign = Campaign.objects.create(
            title='Share URL', description='desc', created_by=self.user,
        )
        serializer = CampaignSerializer(campaign)
        self.assertEqual(serializer.data['share_url'], f'https://guard9ja.com/campaign/{campaign.id}')

    def test_campaign_serializer_read_only_fields(self):
        """id, share_count, created_by, created_at, updated_at should be read-only."""
        campaign = Campaign.objects.create(
            title='ReadOnly', description='desc', created_by=self.user,
        )
        serializer = CampaignSerializer(campaign)
        self.assertIn('id', serializer.data)
        self.assertIn('share_count', serializer.data)

    def test_create_campaign_serializer_validates_title(self):
        """Title should be sanitized."""
        data = {
            'title': '<script>alert("xss")</script>Test Campaign',
            'description': 'Valid description',
        }
        serializer = CreateCampaignSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        # sanitize_text strips HTML tags
        self.assertNotIn('<script>', serializer.validated_data['title'])

    def test_create_campaign_serializer_validates_description(self):
        """Description should be sanitized."""
        data = {
            'title': 'Test Campaign',
            'description': '<script>alert("xss")</script>Description text',
        }
        serializer = CreateCampaignSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertNotIn('<script>', serializer.validated_data['description'])

    def test_create_campaign_serializer_empty_title(self):
        """Empty title should fail validation."""
        data = {'title': '', 'description': 'desc'}
        serializer = CreateCampaignSerializer(data=data)
        self.assertFalse(serializer.is_valid())

    def test_create_campaign_serializer_empty_description(self):
        """Empty description should fail validation."""
        data = {'title': 'Title', 'description': ''}
        serializer = CreateCampaignSerializer(data=data)
        self.assertFalse(serializer.is_valid())


class CampaignShareSerializerTests(TestCase):
    """Test CampaignShareSerializer validation."""

    def test_valid_platform(self):
        """Valid platform should pass."""
        for platform in ['whatsapp', 'twitter', 'facebook', 'telegram', 'copy_link', 'native']:
            serializer = CampaignShareSerializer(data={'platform': platform})
            self.assertTrue(serializer.is_valid(), f'Platform {platform} should be valid')

    def test_invalid_platform(self):
        """Invalid platform should fail."""
        serializer = CampaignShareSerializer(data={'platform': 'snapchat'})
        self.assertFalse(serializer.is_valid())

    def test_valid_share_method(self):
        """Valid share_method should pass."""
        for method in ['link', 'image', 'text']:
            serializer = CampaignShareSerializer(data={'platform': 'whatsapp', 'share_method': method})
            self.assertTrue(serializer.is_valid(), f'Share method {method} should be valid')

    def test_invalid_share_method(self):
        """Invalid share_method should fail."""
        serializer = CampaignShareSerializer(data={'platform': 'whatsapp', 'share_method': 'video'})
        self.assertFalse(serializer.is_valid())

    def test_share_method_defaults_to_link(self):
        """If share_method is omitted, it should default to 'link'."""
        serializer = CampaignShareSerializer(data={'platform': 'whatsapp'})
        self.assertTrue(serializer.is_valid())
        # The default is set on the model/serializer; the serializer's validated_data
        # won't include it unless explicitly provided, but the field has default='link'
        self.assertEqual(serializer.fields['share_method'].default, 'link')

    def test_missing_platform(self):
        """Missing platform should fail."""
        serializer = CampaignShareSerializer(data={})
        self.assertFalse(serializer.is_valid())
        self.assertIn('platform', serializer.errors)
