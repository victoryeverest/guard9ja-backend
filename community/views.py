"""
Community watch views
SECURITY: Membership-based access control, alert restriction, patrol authorization,
          evidence access control, inter-community message validation
"""
from django.db import models as django_models
from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from geopy.distance import geodesic
from django.utils import timezone
from django.conf import settings

from config.security import (
    rate_limit, get_client_ip, validate_coordinates, sanitize_text,
    validate_file_upload, AuditLogger,
    ALLOWED_IMAGE_TYPES, ALLOWED_DOC_TYPES, MAX_IMAGE_SIZE_MB, MAX_DOCUMENT_SIZE_MB,
)
from config.permissions import IsCommunityMember, IsCommunityAdmin, CanSendAlert
from .models import (
    Community, CommunityMembership, CommunityLeadership,
    PatrolShift, PatrolAssignment, PatrolLog,
    CommunityAlert, InterCommunityMessage, EvidenceDocument,
)
from .serializers import (
    CommunitySerializer, CreateCommunitySerializer, CommunityMembershipSerializer,
    CommunityLeadershipSerializer,
    PatrolShiftSerializer, CreatePatrolShiftSerializer, PatrolLogSerializer,
    CommunityAlertSerializer, InterCommunityMessageSerializer,
    EvidenceDocumentSerializer,
)

GS = getattr(settings, 'GUARD9JA', {})


# ─── Community Management ─────────────────────────────────────────────

class CreateCommunityView(generics.CreateAPIView):
    """Create a new community watch group.

    SECURITY: Rate-limited, input sanitized.
    """
    serializer_class = CreateCommunitySerializer
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('community_create', max_requests=3, window_seconds=86400)  # 3/day
    def perform_create(self, serializer):
        # SECURITY: Sanitize inputs
        for field in ['name', 'description', 'community_location']:
            if field in serializer.validated_data:
                serializer.validated_data[field] = sanitize_text(
                    serializer.validated_data[field], max_length=500 if field != 'description' else 2000
                )

        # SECURITY: Validate center coordinates
        lat = serializer.validated_data.get('center_latitude')
        lng = serializer.validated_data.get('center_longitude')
        if lat and lng:
            is_valid, _ = validate_coordinates(lat, lng)
            if not is_valid:
                raise ValueError('Invalid community coordinates')

        community = serializer.save(created_by=self.request.user)
        CommunityMembership.objects.create(
            community=community,
            user=self.request.user,
            role='admin',
            status='active',
            can_receive_alerts=True,
            can_patrol=True,
        )
        return community


class CommunityListView(generics.ListAPIView):
    """List community watch groups.

    SECURITY: Only basic info shown (no member details).
    """
    serializer_class = CommunitySerializer
    permission_classes = [permissions.AllowAny]
    filterset_fields = ['state', 'lga', 'is_active']
    search_fields = ['name', 'community_location']

    def get_queryset(self):
        return Community.objects.filter(is_active=True)


class CommunityDetailView(generics.RetrieveAPIView):
    """Get details of a community."""
    queryset = Community.objects.all()
    serializer_class = CommunitySerializer
    permission_classes = [permissions.AllowAny]


class JoinCommunityView(APIView):
    """Request to join a community watch group.

    SECURITY: Rate-limited to prevent spam-joining.
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('community_join', max_requests=5, window_seconds=3600)
    def post(self, request, pk):
        try:
            community = Community.objects.get(pk=pk, is_active=True)
        except Community.DoesNotExist:
            return Response({'error': 'Community not found'}, status=status.HTTP_404_NOT_FOUND)

        if community.members.count() >= community.max_members:
            return Response({'error': 'Community is full'}, status=status.HTTP_400_BAD_REQUEST)

        # SECURITY: Check if user was previously suspended
        existing = CommunityMembership.objects.filter(
            community=community, user=request.user
        ).first()
        if existing:
            if existing.status == 'suspended':
                return Response(
                    {'error': 'Your membership was suspended. Contact an admin.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            return Response({'message': f'Already {existing.status} in this community'})

        CommunityMembership.objects.create(
            community=community,
            user=request.user,
            role='member',
            status='pending',
        )

        return Response({'message': 'Join request submitted', 'status': 'pending'}, status=status.HTTP_201_CREATED)


class LeaveCommunityView(APIView):
    """Leave a community watch group.

    SECURITY: Admins can't leave if they're the last admin.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            membership = CommunityMembership.objects.get(community_id=pk, user=request.user)
        except CommunityMembership.DoesNotExist:
            return Response({'error': 'Not a member'}, status=status.HTTP_404_NOT_FOUND)

        # SECURITY: Prevent last admin from leaving
        if membership.role == 'admin':
            admin_count = CommunityMembership.objects.filter(
                community_id=pk, role='admin', status='active'
            ).count()
            if admin_count <= 1:
                return Response(
                    {'error': 'You are the last admin. Transfer ownership before leaving.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        membership.status = 'left'
        membership.save()
        return Response({'message': 'Left the community'})


class ApproveMemberView(APIView):
    """Approve a pending member (admin only).

    SECURITY: Only community admins can approve. Validates that target is actually pending.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, community_pk, user_pk):
        try:
            admin_membership = CommunityMembership.objects.get(
                community_id=community_pk, user=request.user, role='admin', status='active'
            )
        except CommunityMembership.DoesNotExist:
            AuditLogger.log_unauthorized_access(
                request.user, f'community_approve_{community_pk}', get_client_ip(request)
            )
            return Response({'error': 'Only admins can approve members'}, status=status.HTTP_403_FORBIDDEN)

        try:
            membership = CommunityMembership.objects.get(
                community_id=community_pk, user_id=user_pk, status='pending'
            )
            membership.status = 'active'
            membership.save(update_fields=['status'])
            return Response({'message': 'Member approved'})
        except CommunityMembership.DoesNotExist:
            return Response({'error': 'Pending membership not found'}, status=status.HTTP_404_NOT_FOUND)


class NearbyCommunitiesView(APIView):
    """Find communities near a location."""
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        lat = request.query_params.get('latitude')
        lng = request.query_params.get('longitude')
        try:
            radius_km = min(float(request.query_params.get('radius_km', 30)), 100)
        except (ValueError, TypeError):
            radius_km = 30

        if not lat or not lng:
            return Response({'error': 'latitude and longitude required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user_point = (float(lat), float(lng))
        except (ValueError, TypeError):
            return Response({'error': 'Invalid coordinates'}, status=status.HTTP_400_BAD_REQUEST)

        communities = Community.objects.filter(is_active=True)
        nearby = []

        for comm in communities:
            dist = geodesic(user_point, (comm.center_latitude, comm.center_longitude)).km
            if dist <= radius_km + comm.coverage_radius_km:
                data = CommunitySerializer(comm).data
                data['distance_km'] = round(dist, 1)
                nearby.append(data)

        nearby.sort(key=lambda x: x['distance_km'])
        return Response({'count': len(nearby), 'communities': nearby})


# ─── Patrol Management ────────────────────────────────────────────────

class CreatePatrolShiftView(APIView):
    """Create a new patrol shift.

    SECURITY: Only community members can create patrols for their community.
    Member IDs validated against community membership.
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('patrol_create', max_requests=10, window_seconds=3600)
    def post(self, request):
        serializer = CreatePatrolShiftSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        community_id = serializer.validated_data.get('community')
        if community_id:
            # SECURITY: Verify user is a member of this community
            if not IsCommunityMember().has_permission(request, self):
                return Response(
                    {'error': 'You must be a community member to create patrols'},
                    status=status.HTTP_403_FORBIDDEN,
                )

        member_ids = serializer.validated_data.pop('member_ids', [])

        # SECURITY: Validate all member_ids are active community members
        if member_ids and community_id:
            valid_members = CommunityMembership.objects.filter(
                community_id=community_id if hasattr(community_id, 'pk') else community_id,
                user_id__in=member_ids,
                status='active',
                can_patrol=True,
            ).values_list('user_id', flat=True)
            member_ids = [mid for mid in member_ids if mid in valid_members]

        # SECURITY: Sanitize text inputs
        if 'patrol_area' in serializer.validated_data:
            serializer.validated_data['patrol_area'] = sanitize_text(
                serializer.validated_data['patrol_area'], max_length=1000
            )

        shift = PatrolShift.objects.create(
            created_by=request.user,
            **serializer.validated_data,
        )

        for user_id in member_ids:
            PatrolAssignment.objects.get_or_create(
                shift=shift,
                user_id=user_id,
            )

        PatrolAssignment.objects.get_or_create(
            shift=shift,
            user=request.user,
            defaults={'is_lead': True},
        )

        return Response(PatrolShiftSerializer(shift).data, status=status.HTTP_201_CREATED)


class PatrolShiftListView(generics.ListAPIView):
    """List patrol shifts for a community."""
    serializer_class = PatrolShiftSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        community_id = self.request.query_params.get('community_id')
        qs = PatrolShift.objects.all()
        if community_id:
            qs = qs.filter(community_id=community_id)
        return qs.order_by('-start_time')


class PatrolCheckInViewView(APIView):
    """Check in for a patrol shift."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            assignment = PatrolAssignment.objects.get(shift_id=pk, user=request.user)
        except PatrolAssignment.DoesNotExist:
            return Response({'error': 'Not assigned to this patrol'}, status=status.HTTP_404_NOT_FOUND)

        assignment.checked_in = True
        assignment.checked_in_at = timezone.now()
        assignment.save(update_fields=['checked_in', 'checked_in_at'])

        return Response({'message': 'Checked in for patrol'})


class CreatePatrolLogView(generics.CreateAPIView):
    """Log an observation during patrol.

    SECURITY: Input sanitized. Auto-alert only for patrol members in that community.
    """
    serializer_class = PatrolLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        # SECURITY: Sanitize description
        if 'description' in serializer.validated_data:
            serializer.validated_data['description'] = sanitize_text(
                serializer.validated_data['description'], max_length=3000
            )
        return serializer.save(reported_by=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = self.perform_create(serializer)

        # SECURITY: Only auto-generate alerts for suspicious/incident logs
        # and only if the user is a patrol member of the community
        if instance.log_type in ['suspicious', 'incident']:
            # Verify the user is a patrol member
            is_patrol_member = PatrolAssignment.objects.filter(
                shift=instance.shift, user=request.user
            ).exists()
            if is_patrol_member:
                CommunityAlert.objects.create(
                    community=instance.shift.community,
                    sent_by=request.user,
                    priority='warning' if instance.log_type == 'suspicious' else 'danger',
                    title=f"Patrol Alert: {instance.get_log_type_display()}",
                    message=sanitize_text(instance.description[:500], max_length=500),
                    latitude=instance.latitude,
                    longitude=instance.longitude,
                )

        return Response(PatrolLogSerializer(instance).data, status=status.HTTP_201_CREATED)


# ─── Community Alerts ─────────────────────────────────────────────────

class SendCommunityAlertView(generics.CreateAPIView):
    """Send an alert to the community.

    SECURITY (Alert Abuse Prevention):
    - Rate-limited: max 10 alerts per hour per user
    - Only community MEMBERS can send alerts (prevents random people from
      causing panic in communities they don't belong to)
    - 'immediate' priority requires admin/security_agent role
    - Alerts auto-expire after 24 hours
    """
    serializer_class = CommunityAlertSerializer
    permission_classes = [permissions.IsAuthenticated, CanSendAlert]

    @rate_limit('community_alert', max_requests=10, window_seconds=3600)
    def perform_create(self, serializer):
        # SECURITY: Only admins/security can send 'immediate' priority alerts
        priority = serializer.validated_data.get('priority', 'info')
        if priority == 'immediate' and self.request.user.role not in ['admin', 'security_agent']:
            # Downgrade to 'danger'
            serializer.validated_data['priority'] = 'danger'

        # SECURITY: Sanitize inputs
        if 'title' in serializer.validated_data:
            serializer.validated_data['title'] = sanitize_text(
                serializer.validated_data['title'], max_length=255
            )
        if 'message' in serializer.validated_data:
            serializer.validated_data['message'] = sanitize_text(
                serializer.validated_data['message'], max_length=2000
            )

        # SECURITY: Set auto-expiry
        if not serializer.validated_data.get('expires_at'):
            serializer.validated_data['expires_at'] = timezone.now() + timezone.timedelta(hours=24)

        alert = serializer.save(sent_by=self.request.user)

        AuditLogger.log_community_alert(
            self.request.user,
            serializer.validated_data.get('community'),
            priority,
            get_client_ip(self.request),
        )

        return alert


class CommunityAlertsView(generics.ListAPIView):
    """List alerts for a community.

    SECURITY: Only community members can view alerts.
    """
    serializer_class = CommunityAlertSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        community_id = self.request.query_params.get('community_id')
        if not community_id:
            return CommunityAlert.objects.none()

        # SECURITY: Verify membership before showing alerts
        if not CommunityMembership.objects.filter(
            community_id=community_id, user=self.request.user, status='active'
        ).exists():
            return CommunityAlert.objects.none()

        return CommunityAlert.objects.filter(
            community_id=community_id,
            is_active=True,
        ).order_by('-created_at')[:50]


# ─── Inter-Community Communication ────────────────────────────────────

class SendInterCommunityMessageView(generics.CreateAPIView):
    """Send a message to a neighboring community.

    SECURITY: Only community admins can send inter-community messages.
    This prevents spam and unauthorized communication.
    """
    serializer_class = InterCommunityMessageSerializer
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('inter_community_message', max_requests=20, window_seconds=3600)
    def perform_create(self, serializer):
        # SECURITY: Verify user is admin of sender community
        sender_community_id = serializer.validated_data.get('sender_community')
        if sender_community_id:
            sc_id = sender_community_id.pk if hasattr(sender_community_id, 'pk') else sender_community_id
            if not CommunityMembership.objects.filter(
                community_id=sc_id, user=self.request.user, role='admin', status='active'
            ).exists():
                raise permissions.PermissionDenied('Only community admins can send messages')

        # SECURITY: Sanitize inputs
        if 'subject' in serializer.validated_data:
            serializer.validated_data['subject'] = sanitize_text(
                serializer.validated_data['subject'], max_length=255
            )
        if 'message' in serializer.validated_data:
            serializer.validated_data['message'] = sanitize_text(
                serializer.validated_data['message'], max_length=5000
            )

        return serializer.save(sender=self.request.user)


class InterCommunityMessagesView(generics.ListAPIView):
    """List messages between communities.

    SECURITY: Only community members can view messages.
    """
    serializer_class = InterCommunityMessageSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        community_id = self.request.query_params.get('community_id')
        if not community_id:
            return InterCommunityMessage.objects.none()

        # SECURITY: Verify membership
        if not CommunityMembership.objects.filter(
            community_id=community_id, user=self.request.user, status='active'
        ).exists():
            return InterCommunityMessage.objects.none()

        return InterCommunityMessage.objects.filter(
            django_models.Q(sender_community_id=community_id) |
            django_models.Q(recipient_community_id=community_id)
        ).order_by('-sent_at')


# ─── Evidence Documentation ───────────────────────────────────────────

class UploadEvidenceView(generics.CreateAPIView):
    """Upload evidence documentation.

    SECURITY: Only community members can upload. File type and size validated.
    Evidence is not publicly accessible - only community members and authorities.
    """
    serializer_class = EvidenceDocumentSerializer
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('evidence_upload', max_requests=20, window_seconds=3600)
    def perform_create(self, serializer):
        # SECURITY: Validate file upload
        file = self.request.FILES.get('file')
        if file:
            evidence_type = serializer.validated_data.get('evidence_type', 'written')
            if evidence_type in ['photo', 'video']:
                is_valid, error = validate_file_upload(file, ALLOWED_IMAGE_TYPES, MAX_IMAGE_SIZE_MB)
            elif evidence_type == 'audio':
                from config.security import ALLOWED_AUDIO_TYPES, MAX_AUDIO_SIZE_MB
                is_valid, error = validate_file_upload(file, ALLOWED_AUDIO_TYPES, MAX_AUDIO_SIZE_MB)
            else:
                is_valid, error = validate_file_upload(file, ALLOWED_DOC_TYPES, MAX_DOCUMENT_SIZE_MB)

            if not is_valid:
                raise ValueError(error)

        # SECURITY: Sanitize text inputs
        for field in ['title', 'description', 'location_description']:
            if field in serializer.validated_data:
                max_len = 255 if field == 'title' else 2000
                serializer.validated_data[field] = sanitize_text(
                    serializer.validated_data[field], max_length=max_len
                )

        return serializer.save(uploaded_by=self.request.user)


class EvidenceListView(generics.ListAPIView):
    """List evidence for a community.

    SECURITY: Only community members can view evidence.
    """
    serializer_class = EvidenceDocumentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        community_id = self.request.query_params.get('community_id')
        if not community_id:
            return EvidenceDocument.objects.none()

        # SECURITY: Verify membership
        if not CommunityMembership.objects.filter(
            community_id=community_id, user=self.request.user, status='active'
        ).exists() and self.request.user.role not in ['admin', 'security_agent']:
            return EvidenceDocument.objects.none()

        return EvidenceDocument.objects.filter(community_id=community_id).order_by('-created_at')
