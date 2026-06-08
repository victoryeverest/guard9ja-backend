"""
Incident views - reporting, mapping, heatmap, safety zones
SECURITY: Anonymous report abuse prevention, corroboration abuse prevention,
          coordinate validation, input sanitization, rate limiting
"""
import math
from django.utils import timezone
from django.conf import settings
from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from geopy.distance import geodesic

from config.security import (
    rate_limit, get_client_ip, validate_coordinates, validate_severity,
    sanitize_text, validate_file_upload, AuditLogger,
    ALLOWED_IMAGE_TYPES, MAX_IMAGE_SIZE_MB,
)
from config.permissions import CanCreateSafetyZone, CanCreateAdvisory
from .models import IncidentType, IncidentReport, IncidentCorroboration, SafetyZone, AreaRiskScore
from .serializers import (
    IncidentTypeSerializer, CreateIncidentReportSerializer, IncidentReportSerializer,
    IncidentMapSerializer, IncidentCorroborationSerializer, CreateCorroborationSerializer,
    SafetyZoneSerializer, AreaRiskScoreSerializer, HeatmapDataSerializer,
)

GS = getattr(settings, 'GUARD9JA', {})


class IncidentTypeListView(generics.ListAPIView):
    """List all incident types."""
    queryset = IncidentType.objects.all()
    serializer_class = IncidentTypeSerializer
    permission_classes = [permissions.AllowAny]


class ReportIncidentView(APIView):
    """Submit a new incident report (supports anonymous).

    SECURITY CONSIDERATIONS (Misinformation & Abuse Prevention):
    - Rate-limited: max 10 reports per hour per user
    - Input validation: coordinates must be within Nigeria, severity must be valid choice
    - Content validation: minimum description length enforced (20 chars)
    - Text sanitization: XSS and injection prevention
    - File validation: only images allowed, size capped at 5MB
    - Audit-logged: all reports are logged with IP for abuse tracking
    - Auto-expiration: reports expire after 24h to prevent stale data
    """
    permission_classes = [permissions.IsAuthenticated]  # FIX: Require auth even for "anonymous" reports

    @rate_limit('incident_report', max_requests=10, window_seconds=3600)
    def post(self, request):
        serializer = CreateIncidentReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        lat = serializer.validated_data['latitude']
        lng = serializer.validated_data['longitude']

        # SECURITY: Validate coordinates within Nigeria
        is_valid, error_msg = validate_coordinates(lat, lng)
        if not is_valid:
            return Response({'error': error_msg}, status=status.HTTP_400_BAD_REQUEST)

        # SECURITY: Validate severity choice
        if not validate_severity(serializer.validated_data.get('severity', 0.3)):
            return Response(
                {'error': 'Invalid severity value'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # SECURITY: Enforce minimum description length (prevents low-effort spam)
        min_len = GS.get('INCIDENT_MIN_DESCRIPTION_LENGTH', 20)
        description = serializer.validated_data.get('description', '')
        if len(description.strip()) < min_len:
            return Response(
                {'error': f'Description must be at least {min_len} characters'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # SECURITY: Sanitize text inputs
        for field in ['title', 'location_description']:
            if field in serializer.validated_data:
                serializer.validated_data[field] = sanitize_text(
                    serializer.validated_data[field], max_length=500
                )
        serializer.validated_data['description'] = sanitize_text(
            description, max_length=GS.get('INCIDENT_MAX_DESCRIPTION_LENGTH', 5000)
        )

        # SECURITY: Validate photo upload
        photo = request.FILES.get('photo')
        if photo:
            is_valid_file, file_error = validate_file_upload(
                photo, ALLOWED_IMAGE_TYPES, MAX_IMAGE_SIZE_MB
            )
            if not is_valid_file:
                return Response({'error': file_error}, status=status.HTTP_400_BAD_REQUEST)

        # SECURITY: Even "anonymous" reports require auth - we track the reporter
        # internally but hide their identity publicly
        is_anonymous = serializer.validated_data.get('is_anonymous', True)

        report = IncidentReport(
            **serializer.validated_data,
            reporter=request.user if request.user.is_authenticated else None,
        )
        report.save()

        # Auto-set expiration (24 hours for active incidents)
        report.expires_at = timezone.now() + timezone.timedelta(hours=24)
        report.save(update_fields=['expires_at'])

        AuditLogger.log_incident_reported(
            request.user, report.id, is_anonymous, get_client_ip(request)
        )

        # TODO: Recalculate area risk score (Celery task)

        return Response(IncidentReportSerializer(report).data, status=status.HTTP_201_CREATED)


class IncidentListView(generics.ListAPIView):
    """List incident reports with filtering.

    SECURITY: No sensitive reporter info exposed for anonymous reports.
    """
    serializer_class = IncidentReportSerializer
    permission_classes = [permissions.AllowAny]
    filterset_fields = ['incident_type', 'status', 'verification_status', 'state', 'lga']
    search_fields = ['title', 'description', 'location_description']

    def get_queryset(self):
        return IncidentReport.objects.filter(
            status='active',
        ).order_by('-severity', '-created_at')


class IncidentDetailView(generics.RetrieveAPIView):
    """Get details of a specific incident report."""
    queryset = IncidentReport.objects.all()
    serializer_class = IncidentReportSerializer
    permission_classes = [permissions.AllowAny]


class IncidentMapView(APIView):
    """Get incident data formatted for map display within a bounding box.

    SECURITY: Bounding box parameters clamped to Nigeria's bounds.
    Coordinates rounded to reduce precision for privacy.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        bounds = GS.get('NIGERIA_BOUNDS', {})
        try:
            south = max(float(request.query_params.get('south', 4.28)), bounds.get('south', 4.28))
            north = min(float(request.query_params.get('north', 13.89)), bounds.get('north', 13.89))
            west = max(float(request.query_params.get('west', 2.67)), bounds.get('west', 2.67))
            east = min(float(request.query_params.get('east', 14.68)), bounds.get('east', 14.68))
        except (ValueError, TypeError):
            return Response({'error': 'Invalid bounding box parameters'}, status=status.HTTP_400_BAD_REQUEST)

        incidents = IncidentReport.objects.filter(
            status='active',
            latitude__gte=south,
            latitude__lte=north,
            longitude__gte=west,
            longitude__lte=east,
        )

        serializer = IncidentMapSerializer(incidents, many=True)
        return Response({'count': len(serializer.data), 'incidents': serializer.data})


class CorroborateIncidentView(APIView):
    """Corroborate (confirm/dispute) an incident report.

    SECURITY (Misinformation Mitigation):
    - Rate-limited: max 20 corroboration per hour
    - One user can only corroborate each incident ONCE
    - Disputes don't immediately change status - require multiple disputes
    - Audit-logged for abuse tracking
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('corroboration', max_requests=20, window_seconds=3600)
    def post(self, request):
        serializer = CreateCorroborationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        incident = serializer.validated_data['incident']

        # SECURITY: Check if user already corroborated this incident
        existing = IncidentCorroboration.objects.filter(
            incident=incident, user=request.user
        ).exists()
        if existing:
            return Response(
                {'error': 'You have already corroborated this incident'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        corroboration = IncidentCorroboration.objects.create(
            user=request.user,
            **serializer.validated_data,
        )

        if serializer.validated_data['corroboration_type'] == 'confirm':
            incident.corroboration_count += 1
            threshold = GS.get('INCIDENT_VERIFICATION_THRESHOLD', 3)
            if incident.corroboration_count >= threshold:
                incident.verification_status = 'verified'
            elif incident.corroboration_count >= 2:
                incident.verification_status = 'partially_verified'
            incident.save(update_fields=['corroboration_count', 'verification_status'])

        elif serializer.validated_data['corroboration_type'] == 'dispute':
            # SECURITY: A single dispute doesn't change status - count disputes
            dispute_count = IncidentCorroboration.objects.filter(
                incident=incident, corroboration_type='dispute'
            ).count()
            # Only mark disputed after 3+ disputes from different users
            if dispute_count >= 3:
                incident.status = 'disputed'
                incident.save(update_fields=['status'])

        AuditLogger.log('incident_corroborated', request.user, {
            'incident_id': str(incident.id),
            'type': serializer.validated_data['corroboration_type'],
            'ip': get_client_ip(request),
        })

        return Response(IncidentCorroborationSerializer(corroboration).data, status=status.HTTP_201_CREATED)


class HeatmapView(APIView):
    """Get security heatmap data (risk scores for areas)."""
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        bounds = GS.get('NIGERIA_BOUNDS', {})
        try:
            south = float(request.query_params.get('south', bounds.get('south', 4.28)))
            north = float(request.query_params.get('north', bounds.get('north', 13.89)))
            west = float(request.query_params.get('west', bounds.get('west', 2.67)))
            east = float(request.query_params.get('east', bounds.get('east', 14.68)))
        except (ValueError, TypeError):
            return Response({'error': 'Invalid parameters'}, status=status.HTTP_400_BAD_REQUEST)

        risk_scores = AreaRiskScore.objects.filter(
            grid_cell_lat__gte=south,
            grid_cell_lat__lte=north,
            grid_cell_lng__gte=west,
            grid_cell_lng__lte=east,
        )

        serializer = HeatmapDataSerializer(risk_scores, many=True)
        return Response({'heatmap': serializer.data})


class SafetyZoneListView(APIView):
    """List safety zones near a location."""
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        lat = request.query_params.get('latitude')
        lng = request.query_params.get('longitude')
        try:
            radius_km = min(float(request.query_params.get('radius_km', 20)), 50)
        except (ValueError, TypeError):
            radius_km = 20
        zone_type = request.query_params.get('zone_type')

        if not lat or not lng:
            return Response({'error': 'latitude and longitude required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user_point = (float(lat), float(lng))
        except (ValueError, TypeError):
            return Response({'error': 'Invalid coordinates'}, status=status.HTTP_400_BAD_REQUEST)

        zones = SafetyZone.objects.all()
        if zone_type:
            zones = zones.filter(zone_type=zone_type)

        nearby_zones = []
        for zone in zones:
            distance = geodesic(user_point, (zone.latitude, zone.longitude)).km
            if distance <= radius_km:
                zone_data = SafetyZoneSerializer(zone).data
                zone_data['distance_km'] = round(distance, 2)
                nearby_zones.append(zone_data)

        nearby_zones.sort(key=lambda x: x['distance_km'])
        return Response({'count': len(nearby_zones), 'zones': nearby_zones})


class IncidentStatsView(APIView):
    """Get incident statistics for a given area."""
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        state = request.query_params.get('state')
        lga = request.query_params.get('lga')
        try:
            days = min(int(request.query_params.get('days', 30)), 365)  # Cap at 1 year
        except (ValueError, TypeError):
            days = 30

        since = timezone.now() - timezone.timedelta(days=days)
        qs = IncidentReport.objects.filter(created_at__gte=since)

        if state:
            qs = qs.filter(state=state)
        if lga:
            qs = qs.filter(lga=lga)

        stats = {
            'total_incidents': qs.count(),
            'by_severity': {},
            'by_type': {},
            'by_verification': {},
            'period_days': days,
        }

        for incident in qs:
            severity_key = str(incident.severity)
            stats['by_severity'][severity_key] = stats['by_severity'].get(severity_key, 0) + 1

            type_key = incident.incident_type.name
            stats['by_type'][type_key] = stats['by_type'].get(type_key, 0) + 1

            stats['by_verification'][incident.verification_status] = \
                stats['by_verification'].get(incident.verification_status, 0) + 1

        return Response(stats)


class CreateSafetyZoneView(generics.CreateAPIView):
    """Submit a new safety zone.

    SECURITY: Only verified users or security agents can create safety zones.
    Prevents fake safety zone injection (which could lure people into danger).
    """
    queryset = SafetyZone.objects.all()
    serializer_class = SafetyZoneSerializer
    permission_classes = [permissions.IsAuthenticated, CanCreateSafetyZone]
