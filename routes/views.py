"""
Routes views - safe route navigation, convoy coordination
SECURITY: Advisory creation restricted, convoy manipulation prevention,
          coordinate validation, input sanitization
"""
from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from geopy.distance import geodesic
from django.utils import timezone
from django.conf import settings

from config.security import (
    rate_limit, get_client_ip, validate_coordinates, sanitize_text,
    AuditLogger,
)
from config.permissions import CanCreateAdvisory
from .models import RoadSegment, Route, RouteSegment, Convoy, ConvoyMembership, TravelAdvisory
from .serializers import (
    RoadSegmentSerializer, RoadSegmentListSerializer,
    RouteSerializer, RouteSearchSerializer,
    ConvoySerializer, CreateConvoySerializer, ConvoyMembershipSerializer,
    TravelAdvisorySerializer,
)

GS = getattr(settings, 'GUARD9JA', {})


class RoadSegmentListView(generics.ListAPIView):
    """List all road segments with risk levels."""
    serializer_class = RoadSegmentListSerializer
    permission_classes = [permissions.AllowAny]
    filterset_fields = ['risk_level', 'state']
    search_fields = ['name', 'segment_start', 'segment_end']

    def get_queryset(self):
        return RoadSegment.objects.all().order_by('risk_score')


class RoadSegmentDetailView(generics.RetrieveAPIView):
    """Get details of a specific road segment."""
    queryset = RoadSegment.objects.all()
    serializer_class = RoadSegmentSerializer
    permission_classes = [permissions.AllowAny]


class RouteSearchView(APIView):
    """Search for safe routes between two points.

    SECURITY: Coordinates validated, results limited.
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RouteSearchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        origin = (serializer.validated_data['origin_latitude'], serializer.validated_data['origin_longitude'])
        destination = (serializer.validated_data['destination_latitude'], serializer.validated_data['destination_longitude'])

        # SECURITY: Validate both coordinates
        for point, label in [(origin, 'Origin'), (destination, 'Destination')]:
            is_valid, error_msg = validate_coordinates(point[0], point[1])
            if not is_valid:
                return Response({'error': f'{label}: {error_msg}'}, status=status.HTTP_400_BAD_REQUEST)

        routes = Route.objects.all()
        matching_routes = []

        for route in routes:
            route_origin = (route.origin_latitude, route.origin_longitude)
            route_dest = (route.destination_latitude, route.destination_longitude)

            origin_dist = geodesic(origin, route_origin).km
            dest_dist = geodesic(destination, route_dest).km

            if origin_dist <= 50 and dest_dist <= 50:
                route_data = RouteSerializer(route).data
                route_data['origin_distance_km'] = round(origin_dist, 1)
                route_data['destination_distance_km'] = round(dest_dist, 1)
                matching_routes.append(route_data)

        matching_routes.sort(key=lambda x: x['overall_risk_score'])

        # SECURITY: Limit results
        matching_routes = matching_routes[:10]

        return Response({
            'count': len(matching_routes),
            'routes': matching_routes,
            'recommendation': matching_routes[0] if matching_routes else None,
        })


class RouteDetailView(generics.RetrieveAPIView):
    """Get details of a specific route."""
    queryset = Route.objects.all()
    serializer_class = RouteSerializer
    permission_classes = [permissions.AllowAny]


class SafeTravelTimesView(APIView):
    """Get recommended safe travel times for a road segment."""
    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        try:
            segment = RoadSegment.objects.get(pk=pk)
        except RoadSegment.DoesNotExist:
            return Response({'error': 'Road segment not found'}, status=status.HTTP_404_NOT_FOUND)

        current_hour = timezone.now().hour
        is_currently_safe = True
        for start, end in segment.dangerous_hours:
            if start <= current_hour <= end:
                is_currently_safe = False
                break

        return Response({
            'segment': segment.name,
            'safe_hours': segment.safe_travel_hours,
            'dangerous_hours': segment.dangerous_hours,
            'current_hour': current_hour,
            'is_currently_safe': is_currently_safe,
            'risk_level': segment.risk_level,
        })


# ─── Convoy Coordination ──────────────────────────────────────────────

class CreateConvoyView(generics.CreateAPIView):
    """Create a new convoy for group travel.

    SECURITY: Rate-limited, input sanitized, departure time must be in the future.
    """
    serializer_class = CreateConvoySerializer
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('convoy_create', max_requests=5, window_seconds=3600)
    def perform_create(self, serializer):
        convoy = serializer.save(organizer=self.request.user)
        ConvoyMembership.objects.create(
            convoy=convoy,
            user=self.request.user,
        )
        return convoy


class ConvoyListView(generics.ListAPIView):
    """List upcoming convoys."""
    serializer_class = ConvoySerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return Convoy.objects.filter(
            departure_time__gte=timezone.now(),
            status__in=['forming', 'ready'],
        ).order_by('departure_time')


class ConvoyDetailView(generics.RetrieveAPIView):
    """Get details of a specific convoy.

    SECURITY: Only members can see full details including meeting point.
    Non-members see limited info.
    """
    queryset = Convoy.objects.all()
    serializer_class = ConvoySerializer
    permission_classes = [permissions.IsAuthenticated]


class JoinConvoyView(APIView):
    """Join an existing convoy.

    SECURITY: Rate-limited to prevent spam-joining. User can only join
    forming convoys. Meeting point details only shared after joining.
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('convoy_join', max_requests=10, window_seconds=3600)
    def post(self, request, pk):
        try:
            convoy = Convoy.objects.get(pk=pk, status='forming')
        except Convoy.DoesNotExist:
            return Response({'error': 'Convoy not available for joining'}, status=status.HTTP_404_NOT_FOUND)

        if convoy.members.count() >= convoy.max_members:
            return Response({'error': 'Convoy is full'}, status=status.HTTP_400_BAD_REQUEST)

        # SECURITY: Validate passenger count
        try:
            passengers = int(request.data.get('number_of_passengers', 1))
            if passengers < 1 or passengers > 10:
                return Response({'error': 'Invalid passenger count (1-10)'}, status=status.HTTP_400_BAD_REQUEST)
        except (ValueError, TypeError):
            passengers = 1

        membership, created = ConvoyMembership.objects.get_or_create(
            convoy=convoy,
            user=request.user,
            defaults={
                'vehicle_description': sanitize_text(
                    request.data.get('vehicle_description', ''), max_length=255
                ),
                'number_of_passengers': passengers,
            }
        )

        if not created:
            return Response({'message': 'Already a member of this convoy'})

        return Response({'message': 'Joined convoy successfully'}, status=status.HTTP_201_CREATED)


class LeaveConvoyView(APIView):
    """Leave a convoy.

    SECURITY: Organizer cannot leave their own convoy - must cancel or transfer.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            convoy = Convoy.objects.get(pk=pk)
            membership = ConvoyMembership.objects.get(convoy=convoy, user=request.user)
        except (Convoy.DoesNotExist, ConvoyMembership.DoesNotExist):
            return Response({'error': 'Not a member'}, status=status.HTTP_404_NOT_FOUND)

        # SECURITY: Organizer can't leave their own convoy
        if convoy.organizer == request.user:
            return Response(
                {'error': 'Organizer cannot leave. Cancel the convoy or transfer ownership.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        membership.delete()
        return Response({'message': 'Left the convoy'})


class UpdateConvoyStatusView(APIView):
    """Update convoy status (organizer only).

    SECURITY: Only the organizer can change status. Valid transitions enforced.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            convoy = Convoy.objects.get(pk=pk, organizer=request.user)
        except Convoy.DoesNotExist:
            AuditLogger.log_unauthorized_access(
                request.user, f'convoy_status_update_{pk}', get_client_ip(request)
            )
            return Response({'error': 'Not the organizer'}, status=status.HTTP_403_FORBIDDEN)

        new_status = request.data.get('status')
        if new_status not in dict(Convoy.STATUS_CHOICES):
            return Response({'error': 'Invalid status'}, status=status.HTTP_400_BAD_REQUEST)

        # SECURITY: Enforce valid status transitions
        valid_transitions = {
            'forming': ['ready', 'cancelled'],
            'ready': ['in_transit', 'cancelled'],
            'in_transit': ['arrived', 'sos_active'],
        }
        allowed = valid_transitions.get(convoy.status, [])
        if new_status not in allowed:
            return Response(
                {'error': f'Cannot transition from {convoy.status} to {new_status}'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        old_status = convoy.status
        convoy.status = new_status
        convoy.save(update_fields=['status'])

        AuditLogger.log('convoy_status_changed', request.user, {
            'convoy_id': str(pk),
            'from': old_status,
            'to': new_status,
            'ip': get_client_ip(request),
        })

        return Response(ConvoySerializer(convoy).data)


# ─── Travel Advisories ────────────────────────────────────────────────

class ActiveAdvisoriesView(generics.ListAPIView):
    """List active travel advisories."""
    serializer_class = TravelAdvisorySerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return TravelAdvisory.objects.filter(is_active=True).order_by('-created_at')


class CreateAdvisoryView(generics.CreateAPIView):
    """Create a travel advisory.

    SECURITY: Only verified users or security agents can create advisories.
    This prevents malicious actors from creating fake advisories that could
    either scare people away from safe routes or lure them into dangerous ones.
    """
    serializer_class = TravelAdvisorySerializer
    permission_classes = [permissions.IsAuthenticated, CanCreateAdvisory]

    @rate_limit('advisory_create', max_requests=10, window_seconds=3600)
    def perform_create(self, serializer):
        # SECURITY: Sanitize inputs
        if 'title' in serializer.validated_data:
            serializer.validated_data['title'] = sanitize_text(
                serializer.validated_data['title'], max_length=255
            )
        if 'description' in serializer.validated_data:
            serializer.validated_data['description'] = sanitize_text(
                serializer.validated_data['description'], max_length=5000
            )
        return serializer.save(created_by=self.request.user)


class NearbySegmentsView(APIView):
    """Find road segments near a given location."""
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        lat = request.query_params.get('latitude')
        lng = request.query_params.get('longitude')
        try:
            radius_km = min(float(request.query_params.get('radius_km', 20)), 100)
        except (ValueError, TypeError):
            radius_km = 20

        if not lat or not lng:
            return Response({'error': 'latitude and longitude required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user_point = (float(lat), float(lng))
        except (ValueError, TypeError):
            return Response({'error': 'Invalid coordinates'}, status=status.HTTP_400_BAD_REQUEST)

        # SECURITY: Validate coordinates
        is_valid, _ = validate_coordinates(user_point[0], user_point[1])
        if not is_valid:
            return Response({'error': 'Coordinates outside valid range'}, status=status.HTTP_400_BAD_REQUEST)

        segments = RoadSegment.objects.all()
        nearby = []

        for seg in segments:
            start_dist = geodesic(user_point, (seg.start_latitude, seg.start_longitude)).km
            end_dist = geodesic(user_point, (seg.end_latitude, seg.end_longitude)).km
            min_dist = min(start_dist, end_dist)

            if min_dist <= radius_km:
                data = RoadSegmentListSerializer(seg).data
                data['distance_km'] = round(min_dist, 1)
                nearby.append(data)

        nearby.sort(key=lambda x: x['distance_km'])
        return Response({'count': len(nearby), 'segments': nearby})
