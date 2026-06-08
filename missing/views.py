"""
Missing persons views
SECURITY: Negotiation log privacy, sighting report validation, ownership checks,
          data masking for public views, rate limiting
"""
import datetime
from rest_framework import generics, status, permissions, filters
from rest_framework.response import Response
from rest_framework.views import APIView
from geopy.distance import geodesic
from django.db.models import Q
from django.utils import timezone as dj_timezone
from django.conf import settings

from config.security import (
    rate_limit, get_client_ip, validate_coordinates, sanitize_text,
    validate_phone_number, AuditLogger, mask_phone_number, mask_email,
)
from .models import MissingPerson, SightingReport, NegotiationLog, FamilySupportGroup, GroupMembership
from .serializers import (
    MissingPersonSerializer, CreateMissingPersonSerializer, MissingPersonSearchSerializer,
    SightingReportSerializer, CreateSightingReportSerializer,
    NegotiationLogSerializer, CreateNegotiationLogSerializer,
    FamilySupportGroupSerializer, GroupMembershipSerializer,
)

GS = getattr(settings, 'GUARD9JA', {})


class RegisterMissingPersonView(generics.CreateAPIView):
    """Register a missing or kidnapped person.

    SECURITY: Rate-limited, input sanitization, coordinate validation.
    Contact info is only shown publicly if user opts in.
    """
    serializer_class = CreateMissingPersonSerializer
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('missing_register', max_requests=20, window_seconds=86400)  # 20/day
    def perform_create(self, serializer):
        return serializer.save(reported_by=self.request.user)

    def create(self, request, *args, **kwargs):
        # SECURITY: Sanitize text inputs
        for field in ['full_name', 'distinguishing_features', 'clothing_description',
                       'health_conditions', 'last_seen_location', 'circumstances',
                       'suspected_perpetrators']:
            if field in request.data:
                request.data[field] = sanitize_text(request.data.get(field, ''), max_length=2000)

        # SECURITY: Validate last seen coordinates if provided
        lat = request.data.get('last_seen_latitude')
        lng = request.data.get('last_seen_longitude')
        if lat and lng:
            is_valid, error_msg = validate_coordinates(float(lat), float(lng))
            if not is_valid:
                return Response({'error': error_msg}, status=status.HTTP_400_BAD_REQUEST)

        # SECURITY: Validate contact phone
        phone = request.data.get('contact_phone', '')
        if phone and not validate_phone_number(phone):
            return Response({'error': 'Invalid contact phone number format'}, status=status.HTTP_400_BAD_REQUEST)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = self.perform_create(serializer)
        output_serializer = MissingPersonSerializer(instance)

        AuditLogger.log('missing_person_registered', request.user, {
            'person_id': str(instance.id),
            'ip': get_client_ip(request),
        })

        return Response(output_serializer.data, status=status.HTTP_201_CREATED)


class MissingPersonListView(generics.ListAPIView):
    """List all active missing persons.

    SECURITY: Public view but contact info is masked unless explicitly made public.
    """
    serializer_class = MissingPersonSearchSerializer
    permission_classes = [permissions.AllowAny]
    filterset_fields = ['status', 'gender', 'state', 'lga']
    search_fields = ['full_name', 'circumstances', 'distinguishing_features']

    def get_queryset(self):
        return MissingPerson.objects.filter(is_active=True).order_by('-created_at')


class MissingPersonDetailView(generics.RetrieveAPIView):
    """Get details of a specific missing person case.

    SECURITY: Contact info is only shown if is_contact_public=True.
    Negotiation logs are NEVER shown in this view.
    """
    queryset = MissingPerson.objects.all()
    permission_classes = [permissions.AllowAny]

    def get_serializer_class(self):
        # Use full serializer but we'll mask sensitive fields
        return MissingPersonSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        data = serializer.data

        # SECURITY: Mask contact info unless explicitly public
        if not instance.is_contact_public:
            if data.get('contact_phone'):
                data['contact_phone'] = mask_phone_number(data['contact_phone'])
            if data.get('contact_email'):
                data['contact_email'] = mask_email(data.get('contact_email', ''))

        return Response(data)


class MissingPersonSearchView(APIView):
    """Search for missing persons by various criteria.

    SECURITY: Input validated and sanitized, results capped at 50.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        query = sanitize_text(request.query_params.get('q', ''), max_length=200)
        state = request.query_params.get('state')
        lga = request.query_params.get('lga')
        gender = request.query_params.get('gender')
        age_min = request.query_params.get('age_min')
        age_max = request.query_params.get('age_max')
        days_missing = request.query_params.get('days_missing')

        qs = MissingPerson.objects.filter(is_active=True)

        if query:
            qs = qs.filter(
                Q(full_name__icontains=query) |
                Q(distinguishing_features__icontains=query) |
                Q(circumstances__icontains=query)
            )
        if state:
            qs = qs.filter(state=sanitize_text(state, max_length=50))
        if lga:
            qs = qs.filter(lga=sanitize_text(lga, max_length=100))
        if gender and gender in ['male', 'female', 'other']:
            qs = qs.filter(gender=gender)
        try:
            if age_min:
                qs = qs.filter(age__gte=int(age_min))
            if age_max:
                qs = qs.filter(age__lte=int(age_max))
        except (ValueError, TypeError):
            pass
        if days_missing:
            try:
                cutoff = dj_timezone.now().date() - datetime.timedelta(days=int(days_missing))
                qs = qs.filter(last_seen_date__gte=cutoff)
            except (ValueError, TypeError):
                pass

        serializer = MissingPersonSearchSerializer(qs[:50], many=True)
        return Response({'count': qs.count(), 'results': serializer.data})


class MyReportedMissingView(generics.ListAPIView):
    """List missing persons reported by the current user."""
    serializer_class = MissingPersonSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return MissingPerson.objects.filter(reported_by=self.request.user)


class UpdateMissingPersonStatusView(APIView):
    """Update the status of a missing person (found, reunited, etc.).

    SECURITY: Only the original reporter or an admin can update status.
    This prevents false "found" reports from malicious actors.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            person = MissingPerson.objects.get(pk=pk)
        except MissingPerson.DoesNotExist:
            return Response({'error': 'Missing person not found'}, status=status.HTTP_404_NOT_FOUND)

        # SECURITY: Only the reporter or admin/security_agent can update
        if person.reported_by != request.user and request.user.role not in ['admin', 'security_agent']:
            AuditLogger.log_unauthorized_access(
                request.user, f'missing_person_status_update_{pk}', get_client_ip(request)
            )
            return Response(
                {'error': 'Only the reporter or authorities can update this status'},
                status=status.HTTP_403_FORBIDDEN,
            )

        new_status = request.data.get('status')
        if new_status not in dict(MissingPerson.STATUS_CHOICES):
            return Response({'error': 'Invalid status'}, status=status.HTTP_400_BAD_REQUEST)

        person.status = new_status
        if new_status in ['found_alive', 'found_deceased', 'reunited']:
            person.is_active = False
        person.save()

        AuditLogger.log('missing_person_status_updated', request.user, {
            'person_id': str(pk),
            'new_status': new_status,
            'ip': get_client_ip(request),
        })

        return Response(MissingPersonSerializer(person).data)


# ─── Sighting Reports ─────────────────────────────────────────────────

class ReportSightingView(generics.CreateAPIView):
    """Report a sighting of a missing person.

    SECURITY: Rate-limited, input sanitization, coordinates validated.
    Even anonymous sightings require auth to prevent spam.
    """
    serializer_class = CreateSightingReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('sighting_report', max_requests=15, window_seconds=3600)
    def perform_create(self, serializer):
        return serializer.save(reporter=self.request.user)

    def create(self, request, *args, **kwargs):
        # SECURITY: Sanitize text inputs
        for field in ['sighting_description', 'location_description',
                       'captor_description', 'vehicle_description']:
            if field in request.data:
                request.data[field] = sanitize_text(request.data.get(field, ''), max_length=2000)

        # SECURITY: Validate coordinates if provided
        lat = request.data.get('latitude')
        lng = request.data.get('longitude')
        if lat and lng:
            try:
                is_valid, _ = validate_coordinates(float(lat), float(lng))
                if not is_valid:
                    return Response({'error': 'Invalid coordinates'}, status=status.HTTP_400_BAD_REQUEST)
            except (ValueError, TypeError):
                return Response({'error': 'Invalid coordinate format'}, status=status.HTTP_400_BAD_REQUEST)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = self.perform_create(serializer)

        # TODO: Notify the family of the missing person

        return Response(SightingReportSerializer(instance).data, status=status.HTTP_201_CREATED)


class SightingListView(generics.ListAPIView):
    """List sightings for a specific missing person.

    SECURITY: Reporter identity is hidden for anonymous sightings.
    """
    serializer_class = SightingReportSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return SightingReport.objects.filter(
            missing_person_id=self.kwargs['person_id']
        ).order_by('-sighting_date')


class SightingMapView(APIView):
    """Get all sighting locations for a missing person (for map display).

    SECURITY: Coordinates rounded to reduce precision.
    Anonymous reporter details are excluded.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request, person_id):
        sightings = SightingReport.objects.filter(
            missing_person_id=person_id,
            latitude__isnull=False,
        ).order_by('sighting_date')

        data = []
        for s in sightings:
            data.append({
                'id': str(s.id),
                # SECURITY: Round coordinates to ~1km precision for public view
                'latitude': round(s.latitude, 2),
                'longitude': round(s.longitude, 2),
                'date': s.sighting_date,
                'time': s.sighting_time,
                'confidence': s.confidence,
                'direction': s.direction_heading,
                # SECURITY: Truncate description to prevent info leaks
                'description': sanitize_text(s.sighting_description[:200], max_length=200),
            })

        return Response({'sightings': data})


# ─── Negotiation Logs ─────────────────────────────────────────────────

class CreateNegotiationLogView(generics.CreateAPIView):
    """Log a negotiation communication.

    SECURITY: Rate-limited. Only the family member who owns the case can log.
    These logs contain extremely sensitive data - ransom amounts, phone numbers
    of kidnappers, etc. Strict access control is critical.
    """
    serializer_class = CreateNegotiationLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('negotiation_log', max_requests=30, window_seconds=3600)
    def perform_create(self, serializer):
        return serializer.save(logged_by=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # SECURITY: Verify the user owns this missing person case
        person_id = serializer.validated_data.get('missing_person')
        if person_id:
            if not MissingPerson.objects.filter(
                pk=person_id.pk if hasattr(person_id, 'pk') else person_id,
                reported_by=request.user
            ).exists() and request.user.role not in ['admin', 'security_agent']:
                AuditLogger.log_unauthorized_access(
                    request.user, f'negotiation_log_create', get_client_ip(request)
                )
                return Response(
                    {'error': 'Only the reporter can log negotiations for this case'},
                    status=status.HTTP_403_FORBIDDEN,
                )

        # SECURITY: Sanitize text inputs
        if 'summary' in serializer.validated_data:
            serializer.validated_data['summary'] = sanitize_text(
                serializer.validated_data['summary'], max_length=5000
            )

        instance = self.perform_create(serializer)

        AuditLogger.log_negotiation_access(
            request.user,
            serializer.validated_data.get('missing_person', ''),
            get_client_ip(request),
        )

        return Response(NegotiationLogSerializer(instance).data, status=status.HTTP_201_CREATED)


class NegotiationLogListView(generics.ListAPIView):
    """List negotiation logs for a missing person.

    SECURITY: ONLY the reporter who owns the case can view negotiation logs.
    These contain ransom amounts, kidnapper phone numbers, etc.
    Admin and security agents can also access for investigation.
    """
    serializer_class = NegotiationLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        person_id = self.kwargs.get('person_id')
        # SECURITY: Verify ownership
        try:
            person = MissingPerson.objects.get(pk=person_id)
        except MissingPerson.DoesNotExist:
            return NegotiationLog.objects.none()

        if person.reported_by != self.request.user and self.request.user.role not in ['admin', 'security_agent']:
            AuditLogger.log_unauthorized_access(
                self.request.user,
                f'negotiation_log_list_{person_id}',
                get_client_ip(self.request),
            )
            return NegotiationLog.objects.none()

        return NegotiationLog.objects.filter(
            missing_person_id=person_id,
            logged_by=self.request.user,
        ).order_by('-date_time')


class NegotiationAnalysisView(APIView):
    """Analyze negotiation patterns for a missing person case.

    SECURITY: Same access rules as negotiation logs - reporter + authorities only.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, person_id):
        # SECURITY: Verify ownership
        try:
            person = MissingPerson.objects.get(pk=person_id)
        except MissingPerson.DoesNotExist:
            return Response({'error': 'Not found'}, status=status.HTTP_404_NOT_FOUND)

        if person.reported_by != request.user and request.user.role not in ['admin', 'security_agent']:
            AuditLogger.log_unauthorized_access(
                request.user, f'negotiation_analysis_{person_id}', get_client_ip(request)
            )
            return Response({'error': 'Access denied'}, status=status.HTTP_403_FORBIDDEN)

        logs = NegotiationLog.objects.filter(
            missing_person_id=person_id,
            logged_by=request.user,
        )

        analysis = {
            'total_communications': logs.count(),
            'communication_types': {},
            'phone_numbers_seen': set(),
            'ransom_demands': [],
            'cell_towers_seen': set(),
            'time_patterns': [],
        }

        for log in logs:
            ct = log.get_communication_type_display()
            analysis['communication_types'][ct] = analysis['communication_types'].get(ct, 0) + 1

            if log.contact_number:
                analysis['phone_numbers_seen'].add(log.contact_number)
            if log.caller_cell_tower:
                analysis['cell_towers_seen'].add(log.caller_cell_tower)
            if log.ransom_amount:
                analysis['ransom_demands'].append({
                    'amount': str(log.ransom_amount),
                    'currency': log.ransom_currency,
                    'date': log.date_time.isoformat(),
                })
            analysis['time_patterns'].append(log.date_time.hour)

        # SECURITY: Mask phone numbers in response unless user is authority
        if request.user.role not in ['admin', 'security_agent']:
            analysis['phone_numbers_seen'] = [mask_phone_number(p) for p in analysis['phone_numbers_seen']]
        else:
            analysis['phone_numbers_seen'] = list(analysis['phone_numbers_seen'])

        analysis['cell_towers_seen'] = list(analysis['cell_towers_seen'])

        if analysis['time_patterns']:
            from collections import Counter
            hour_counts = Counter(analysis['time_patterns'])
            analysis['most_common_hours'] = hour_counts.most_common(5)

        return Response(analysis)


# ─── Family Support Groups ────────────────────────────────────────────

class SupportGroupListView(generics.ListAPIView):
    """List family support groups."""
    serializer_class = FamilySupportGroupSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ['state']
    search_fields = ['name', 'description']

    def get_queryset(self):
        # SECURITY: Only show non-private groups, or private groups the user is in
        from django.db.models import Q
        return FamilySupportGroup.objects.filter(
            Q(is_private=False) | Q(members=request.user)
        ).distinct()


class CreateSupportGroupView(generics.CreateAPIView):
    """Create a new family support group."""
    serializer_class = FamilySupportGroupSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        group = serializer.save(created_by=self.request.user)
        GroupMembership.objects.create(
            group=group,
            user=self.request.user,
            role='admin'
        )


class JoinSupportGroupView(APIView):
    """Join a family support group."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            group = FamilySupportGroup.objects.get(pk=pk)
        except FamilySupportGroup.DoesNotExist:
            return Response({'error': 'Group not found'}, status=status.HTTP_404_NOT_FOUND)

        # SECURITY: Check if private group - only allow if invited
        if group.is_private:
            return Response(
                {'error': 'This is a private group. You need an invitation to join.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        membership, created = GroupMembership.objects.get_or_create(
            group=group,
            user=request.user,
            defaults={'role': 'member'}
        )

        if not created:
            return Response({'message': 'Already a member'})

        return Response({'message': f'Joined {group.name} successfully'})


class LeaveSupportGroupView(APIView):
    """Leave a family support group."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            membership = GroupMembership.objects.get(group_id=pk, user=request.user)
            # SECURITY: Prevent last admin from leaving
            if membership.role == 'admin':
                admin_count = GroupMembership.objects.filter(
                    group_id=pk, role='admin'
                ).count()
                if admin_count <= 1:
                    return Response(
                        {'error': 'You are the last admin. Transfer ownership before leaving.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            membership.delete()
            return Response({'message': 'Left the group'})
        except GroupMembership.DoesNotExist:
            return Response({'error': 'Not a member'}, status=status.HTTP_404_NOT_FOUND)
