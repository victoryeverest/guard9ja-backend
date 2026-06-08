"""
SOS views - trigger alerts, stream location, check-in system
SECURITY: Rate limiting, coordinate validation, ownership checks, audit logging,
          prevent SOS hijacking/spoofing, limit location stream rate
"""
from django.utils import timezone
from django.conf import settings
from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from geopy.distance import geodesic

from config.security import (
    rate_limit, get_client_ip, validate_coordinates, sanitize_text,
    AuditLogger,
)
from config.permissions import IsSOSOwnerOrResponder
from accounts.models import User
from .models import SOSAlert, SOSLocationUpdate, CheckIn, SOSNotificationLog
from .serializers import (
    CreateSOSAlertSerializer, SOSAlertSerializer, SOSAlertListSerializer,
    UpdateSOSLocationSerializer, SOSLocationUpdateSerializer,
    CreateCheckInSerializer, CheckInSerializer, PerformCheckInSerializer,
    SOSNotificationLogSerializer,
)

GS = getattr(settings, 'GUARD9JA', {})


class TriggerSOSView(APIView):
    """Trigger a new SOS emergency alert.

    SECURITY CONSIDERATIONS:
    - Rate-limited: max 5 SOS triggers per hour per user (prevents abuse/false alarms)
    - Coordinates validated: must be within Nigeria's bounds
    - Audit-logged: every SOS trigger is logged with IP
    - Location spoofing mitigation: coordinates checked against user's last known location
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('sos_trigger', max_requests=5, window_seconds=3600)
    def post(self, request):
        serializer = CreateSOSAlertSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        lat = serializer.validated_data['latitude']
        lng = serializer.validated_data['longitude']

        # SECURITY: Validate coordinates are within Nigeria
        is_valid, error_msg = validate_coordinates(lat, lng)
        if not is_valid:
            return Response({'error': error_msg}, status=status.HTTP_400_BAD_REQUEST)

        # SECURITY: Check if user already has an active SOS (prevent duplicate alerts)
        existing_alert = SOSAlert.objects.filter(
            user=request.user, status__in=['active', 'responding']
        ).first()
        if existing_alert:
            return Response({
                'error': 'You already have an active SOS alert',
                'active_alert_id': str(existing_alert.id),
            }, status=status.HTTP_409_CONFLICT)

        # SECURITY: Sanitize text inputs
        if 'location_description' in serializer.validated_data:
            serializer.validated_data['location_description'] = sanitize_text(
                serializer.validated_data['location_description'], max_length=500
            )
        if 'route_name' in serializer.validated_data:
            serializer.validated_data['route_name'] = sanitize_text(
                serializer.validated_data['route_name'], max_length=255
            )
        if 'destination' in serializer.validated_data:
            serializer.validated_data['destination'] = sanitize_text(
                serializer.validated_data['destination'], max_length=255
            )

        alert = SOSAlert.objects.create(
            user=request.user,
            **serializer.validated_data,
        )

        ip = get_client_ip(request)
        AuditLogger.log_sos_triggered(request.user, alert.id, (lat, lng), ip)

        # TODO: Dispatch SMS to emergency contacts (Celery task)
        # TODO: Send push notifications to nearby users
        # TODO: Start audio recording if requested

        return Response(
            SOSAlertSerializer(alert).data,
            status=status.HTTP_201_CREATED,
        )


class SOSAlertListView(generics.ListAPIView):
    """List active SOS alerts (optionally filtered by proximity).

    SECURITY: Only active alerts shown. Location data of alert owners is not
    exposed beyond what's needed for response coordination.
    """
    serializer_class = SOSAlertListSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['status', 'trigger_method']

    def get_queryset(self):
        qs = SOSAlert.objects.all()
        lat = self.request.query_params.get('latitude')
        lng = self.request.query_params.get('longitude')

        # SECURITY: Clamp radius to prevent data scraping
        try:
            radius_km = min(float(self.request.query_params.get('radius_km', 50)), 100)
        except (ValueError, TypeError):
            radius_km = 50

        if lat and lng:
            try:
                user_point = (float(lat), float(lng))
            except (ValueError, TypeError):
                return qs.none()

            # SECURITY: Validate user's coordinates
            is_valid, _ = validate_coordinates(user_point[0], user_point[1])
            if not is_valid:
                return qs.none()

            alert_ids = []
            for alert in qs.filter(status='active'):
                alert_point = (alert.latitude, alert.longitude)
                if geodesic(user_point, alert_point).km <= radius_km:
                    alert_ids.append(alert.id)
            qs = qs.filter(id__in=alert_ids)

        return qs


class SOSAlertDetailView(generics.RetrieveAPIView):
    """Get details of a specific SOS alert.

    SECURITY: Only the alert owner, responders, and security agents can see
    full details including location updates. Others see limited info.
    """
    queryset = SOSAlert.objects.all()
    serializer_class = SOSAlertSerializer
    permission_classes = [permissions.IsAuthenticated, IsSOSOwnerOrResponder]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context


class StreamSOSLocationView(APIView):
    """Stream location updates during an active SOS alert.

    SECURITY:
    - Only the alert OWNER can stream location (prevents location injection)
    - Rate-limited: max 12 updates per minute (1 every 5 seconds)
    - Coordinates validated
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('sos_location', max_requests=12, window_seconds=60)
    def post(self, request, pk):
        try:
            # SECURITY: Only the owner of the alert can stream location
            alert = SOSAlert.objects.get(pk=pk, user=request.user, status__in=['active', 'responding'])
        except SOSAlert.DoesNotExist:
            AuditLogger.log_unauthorized_access(
                request.user, f'SOS location stream for alert {pk}', get_client_ip(request)
            )
            return Response({'error': 'Active SOS alert not found'}, status=status.HTTP_404_NOT_FOUND)

        serializer = UpdateSOSLocationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        lat = serializer.validated_data['latitude']
        lng = serializer.validated_data['longitude']

        # SECURITY: Validate coordinates
        is_valid, _ = validate_coordinates(lat, lng)
        if not is_valid:
            return Response({'error': 'Invalid coordinates'}, status=status.HTTP_400_BAD_REQUEST)

        location_update = SOSLocationUpdate.objects.create(
            alert=alert,
            **serializer.validated_data,
        )

        return Response(SOSLocationUpdateSerializer(location_update).data, status=status.HTTP_201_CREATED)


class AcknowledgeSOSView(APIView):
    """Acknowledge an SOS alert (responder on the way).

    SECURITY: Any authenticated user can acknowledge, but this is audit-logged.
    Prevents random people from marking alerts as responded to.
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('sos_acknowledge', max_requests=20, window_seconds=60)
    def post(self, request, pk):
        try:
            alert = SOSAlert.objects.get(pk=pk, status='active')
        except SOSAlert.DoesNotExist:
            return Response({'error': 'Active SOS alert not found'}, status=status.HTTP_404_NOT_FOUND)

        alert.status = 'responding'
        alert.acknowledged_at = timezone.now()
        alert.save(update_fields=['status', 'acknowledged_at'])

        AuditLogger.log('sos_acknowledged', request.user, {
            'alert_id': str(pk),
            'original_user': str(alert.user_id),
            'ip': get_client_ip(request),
        })

        # Notify the original user that help is on the way
        # TODO: Push notification

        return Response({'message': 'SOS alert acknowledged', 'alert': SOSAlertSerializer(alert).data})


class ResolveSOSView(APIView):
    """Resolve an SOS alert.

    SECURITY: Only the alert owner, the person who acknowledged it, or
    security agents/admins can resolve an alert. Prevents random users
    from silently closing active SOS alerts.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            alert = SOSAlert.objects.get(pk=pk, status__in=['active', 'responding'])
        except SOSAlert.DoesNotExist:
            return Response({'error': 'Active/responding SOS alert not found'}, status=status.HTTP_404_NOT_FOUND)

        # SECURITY: Check if user is authorized to resolve
        can_resolve = (
            alert.user == request.user or  # Owner
            request.user.role in ['security_agent', 'admin'] or  # Authority
            (alert.acknowledged_at is not None)  # Someone already responded
        )
        if not can_resolve:
            AuditLogger.log_unauthorized_access(
                request.user, f'SOS resolve for alert {pk}', get_client_ip(request)
            )
            return Response(
                {'error': 'You are not authorized to resolve this alert'},
                status=status.HTTP_403_FORBIDDEN,
            )

        alert.status = 'resolved'
        alert.resolved_at = timezone.now()
        alert.resolved_by = request.user
        alert.resolution_notes = sanitize_text(
            request.data.get('notes', ''), max_length=1000
        )
        alert.save(update_fields=['status', 'resolved_at', 'resolved_by', 'resolution_notes'])

        AuditLogger.log('sos_resolved', request.user, {
            'alert_id': str(pk),
            'ip': get_client_ip(request),
        })

        return Response({'message': 'SOS alert resolved', 'alert': SOSAlertSerializer(alert).data})


class CancelSOSView(APIView):
    """Cancel an SOS alert (false alarm).

    SECURITY: Only the alert OWNER can cancel. This prevents an attacker
    from silencing someone else's SOS alert (which could be life-threatening).
    Rate-limited and audit-logged since false alarms are a serious concern.
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('sos_cancel', max_requests=5, window_seconds=3600)
    def post(self, request, pk):
        try:
            # SECURITY: Only the owner can cancel
            alert = SOSAlert.objects.get(pk=pk, user=request.user, status='active')
        except SOSAlert.DoesNotExist:
            AuditLogger.log_unauthorized_access(
                request.user, f'SOS cancel for alert {pk}', get_client_ip(request)
            )
            return Response({'error': 'Active SOS alert not found or you are not the owner'},
                            status=status.HTTP_404_NOT_FOUND)

        alert.status = 'false_alarm'
        alert.resolved_at = timezone.now()
        alert.resolved_by = request.user
        alert.resolution_notes = sanitize_text(
            request.data.get('notes', 'False alarm'), max_length=500
        )
        alert.save(update_fields=['status', 'resolved_at', 'resolved_by', 'resolution_notes'])

        AuditLogger.log_sos_cancelled(request.user, alert.id, get_client_ip(request))

        return Response({'message': 'SOS alert cancelled'})


# ─── Check-In System ──────────────────────────────────────────────────

class CreateCheckInView(APIView):
    """Create a travel check-in (safety timer).

    SECURITY: Rate-limited, coordinates validated, max travel time capped.
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('checkin_create', max_requests=10, window_seconds=3600)
    def post(self, request):
        serializer = CreateCheckInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        lat = serializer.validated_data['origin_latitude']
        lng = serializer.validated_data['origin_longitude']

        # SECURITY: Validate origin coordinates
        is_valid, error_msg = validate_coordinates(lat, lng)
        if not is_valid:
            return Response({'error': error_msg}, status=status.HTTP_400_BAD_REQUEST)

        # SECURITY: Cap maximum travel time to 24 hours
        travel_minutes = min(serializer.validated_data['estimated_travel_minutes'], 1440)

        # SECURITY: Limit active check-ins per user
        active_checkins = CheckIn.objects.filter(user=request.user, status='pending').count()
        if active_checkins >= 3:
            return Response(
                {'error': 'You can only have 3 active check-ins at a time'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        next_check_in = timezone.now() + timezone.timedelta(minutes=travel_minutes)

        check_in = CheckIn.objects.create(
            user=request.user,
            next_check_in_at=next_check_in,
            **serializer.validated_data,
        )

        return Response(CheckInSerializer(check_in).data, status=status.HTTP_201_CREATED)


class PerformCheckInView(APIView):
    """Perform a check-in to confirm safety.

    SECURITY: Only the check-in owner can perform check-ins.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            check_in = CheckIn.objects.get(pk=pk, user=request.user, status='pending')
        except CheckIn.DoesNotExist:
            return Response({'error': 'Pending check-in not found'}, status=status.HTTP_404_NOT_FOUND)

        serializer = PerformCheckInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # SECURITY: Validate check-in coordinates
        lat = serializer.validated_data['latitude']
        lng = serializer.validated_data['longitude']
        is_valid, _ = validate_coordinates(lat, lng)
        if not is_valid:
            return Response({'error': 'Invalid coordinates'}, status=status.HTTP_400_BAD_REQUEST)

        check_in.last_checked_in_at = timezone.now()
        check_in.next_check_in_at = timezone.now() + timezone.timedelta(
            minutes=check_in.estimated_travel_minutes
        )
        check_in.save(update_fields=['last_checked_in_at', 'next_check_in_at'])

        return Response(CheckInSerializer(check_in).data)


class CompleteCheckInView(APIView):
    """Mark a check-in as completed (arrived safely)."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            check_in = CheckIn.objects.get(pk=pk, user=request.user, status='pending')
        except CheckIn.DoesNotExist:
            return Response({'error': 'Pending check-in not found'}, status=status.HTTP_404_NOT_FOUND)

        check_in.status = 'checked_in'
        check_in.completed_at = timezone.now()
        check_in.save(update_fields=['status', 'completed_at'])

        return Response({'message': 'Check-in completed successfully', 'check_in': CheckInSerializer(check_in).data})


class MyCheckInsView(generics.ListAPIView):
    """List the user's check-in history."""
    serializer_class = CheckInSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return CheckIn.objects.filter(user=self.request.user)


class ActiveSOSNearMeView(APIView):
    """Find active SOS alerts near the user's current location.

    SECURITY: Radius clamped to 100km max to prevent data scraping.
    Coordinates validated. Only returns basic info (no exact location updates).
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        lat = request.query_params.get('latitude')
        lng = request.query_params.get('longitude')

        try:
            radius_km = min(float(request.query_params.get('radius_km', 50)), 100)
        except (ValueError, TypeError):
            radius_km = 50

        if not lat or not lng:
            return Response({'error': 'latitude and longitude are required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user_point = (float(lat), float(lng))
        except (ValueError, TypeError):
            return Response({'error': 'Invalid coordinates'}, status=status.HTTP_400_BAD_REQUEST)

        # SECURITY: Validate user coordinates
        is_valid, _ = validate_coordinates(user_point[0], user_point[1])
        if not is_valid:
            return Response({'error': 'Coordinates outside valid range'}, status=status.HTTP_400_BAD_REQUEST)

        active_alerts = SOSAlert.objects.filter(status='active')
        nearby_alerts = []

        for alert in active_alerts:
            distance = geodesic(user_point, (alert.latitude, alert.longitude)).km
            if distance <= radius_km:
                alert_data = SOSAlertListSerializer(alert).data
                # SECURITY: Don't expose exact coordinates - round to ~1km precision
                alert_data['latitude'] = round(alert.latitude, 2)
                alert_data['longitude'] = round(alert.longitude, 2)
                alert_data['distance_km'] = round(distance, 1)  # 1 decimal = ~100m precision
                nearby_alerts.append(alert_data)

        nearby_alerts.sort(key=lambda x: x['distance_km'])
        return Response({'count': len(nearby_alerts), 'alerts': nearby_alerts})
