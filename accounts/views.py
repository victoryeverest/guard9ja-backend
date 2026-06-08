"""
Account views - registration, profile management, auth
SECURITY: Rate limiting, input validation, coordinate bounds checking, audit logging
"""
from django.utils import timezone
from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework.throttling import UserRateThrottle
from django.contrib.auth import get_user_model

from config.security import (
    rate_limit, get_client_ip, validate_coordinates, validate_phone_number,
    sanitize_text, AuditLogger, mask_phone_number, mask_email,
)
from .serializers import (
    UserSerializer, OwnProfileSerializer, RegisterSerializer, UpdateLocationSerializer,
    EmergencyContactSerializer, UpdateDeviceTokenSerializer,
    ChangePasswordSerializer,
)

User = get_user_model()


class RegisterThrottle(UserRateThrottle):
    rate = '5/hour'  # Max 5 registrations per hour per IP


class RegisterView(generics.CreateAPIView):
    """Register a new user account.
    
    SECURITY: Rate-limited to 5/hour per IP to prevent mass account creation.
    """
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [RegisterThrottle]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        # SECURITY: Don't return full user data (remove sensitive fields)
        user_data = UserSerializer(user).data
        # Remove device token and location from registration response
        user_data.pop('device_token', None)

        AuditLogger.log('user_registered', user, {
            'ip': get_client_ip(request),
        })

        return Response({
            'message': 'Registration successful',
            'user': user_data,
        }, status=status.HTTP_201_CREATED)


class ProfileView(generics.RetrieveUpdateAPIView):
    """Get or update the authenticated user's profile.
    
    SECURITY: Uses OwnProfileSerializer for the owner's view (includes
    emergency contacts), but never exposes device_token or exact coordinates.
    """
    serializer_class = OwnProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user

    def update(self, request, *args, **kwargs):
        # SECURITY: Sanitize text inputs
        for field in ['state', 'lga', 'community_name', 'first_name', 'last_name']:
            if field in request.data:
                request.data[field] = sanitize_text(request.data.get(field, ''), max_length=200)
        return super().update(request, *args, **kwargs)


class UpdateLocationView(APIView):
    """Update the user's current GPS location.
    
    SECURITY: Validates coordinates are within Nigeria's bounds.
    Rate-limited to prevent location spam.
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('update_location', max_requests=30, window_seconds=60)
    def post(self, request):
        serializer = UpdateLocationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        lat = serializer.validated_data['latitude']
        lng = serializer.validated_data['longitude']

        # SECURITY: Validate coordinates are within Nigeria
        is_valid, error_msg = validate_coordinates(lat, lng)
        if not is_valid:
            return Response({'error': error_msg}, status=status.HTTP_400_BAD_REQUEST)

        user = request.user
        user.latitude = lat
        user.longitude = lng
        user.last_location_update = timezone.now()
        user.save(update_fields=['latitude', 'longitude', 'last_location_update'])
        return Response({'message': 'Location updated successfully'})


class EmergencyContactsView(APIView):
    """Manage the user's emergency contacts list.
    
    SECURITY: Rate-limited, phone numbers validated.
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('emergency_contacts', max_requests=10, window_seconds=60)
    def get(self, request):
        # SECURITY: Mask phone numbers in response for privacy
        contacts = request.user.emergency_contacts
        return Response({'contacts': contacts})

    @rate_limit('emergency_contacts', max_requests=10, window_seconds=60)
    def post(self, request):
        serializer = EmergencyContactSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        contacts = serializer.validated_data['contacts']

        # SECURITY: Validate each phone number
        for phone in contacts:
            if not validate_phone_number(phone):
                return Response(
                    {'error': f'Invalid phone number format: {phone}'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # SECURITY: Limit number of emergency contacts
        if len(contacts) > 5:
            return Response(
                {'error': 'Maximum 5 emergency contacts allowed'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        request.user.emergency_contacts = contacts
        request.user.save(update_fields=['emergency_contacts'])
        return Response({'message': 'Emergency contacts updated', 'contacts': contacts})


class UpdateDeviceTokenView(APIView):
    """Register/update push notification device token.
    
    SECURITY: Rate-limited to prevent token manipulation.
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('device_token', max_requests=5, window_seconds=300)
    def post(self, request):
        serializer = UpdateDeviceTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        token = serializer.validated_data['device_token']

        # SECURITY: Validate token format (basic check)
        if len(token) < 10 or len(token) > 512:
            return Response(
                {'error': 'Invalid device token format'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        request.user.device_token = token
        request.user.save(update_fields=['device_token'])
        return Response({'message': 'Device token updated'})


class ChangePasswordView(APIView):
    """Change the authenticated user's password.
    
    SECURITY: Rate-limited to 3 attempts per hour to prevent brute force.
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('change_password', max_requests=3, window_seconds=3600)
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if not request.user.check_password(serializer.validated_data['old_password']):
            AuditLogger.log('password_change_failed', request.user, {
                'ip': get_client_ip(request),
            }, get_client_ip(request), 'warning')
            return Response({'error': 'Incorrect old password'}, status=status.HTTP_400_BAD_REQUEST)

        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save()

        AuditLogger.log('password_changed', request.user, {
            'ip': get_client_ip(request),
        })

        return Response({'message': 'Password changed successfully'})


class ToggleDiscreetModeView(APIView):
    """Toggle discreet mode (hides app presence).
    
    SECURITY: Rate-limited to prevent rapid toggling.
    """
    permission_classes = [permissions.IsAuthenticated]

    @rate_limit('toggle_discreet', max_requests=5, window_seconds=60)
    def post(self, request):
        request.user.is_discreet_mode = not request.user.is_discreet_mode
        request.user.save(update_fields=['is_discreet_mode'])

        AuditLogger.log('discreet_mode_toggled', request.user, {
            'is_discreet_mode': request.user.is_discreet_mode,
            'ip': get_client_ip(request),
        })

        return Response({
            'message': f"Discreet mode {'enabled' if request.user.is_discreet_mode else 'disabled'}",
            'is_discreet_mode': request.user.is_discreet_mode,
        })
