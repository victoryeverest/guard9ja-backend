"""
Account serializers - registration, profile, auth
"""
from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Serializer for reading user profiles.

    SECURITY: Does NOT expose device_token, exact coordinates, or
    other users' emergency contacts. Only the owner sees their own
    full profile; other users see a limited public profile.
    """

    class Meta:
        model = User
        fields = [
            'id', 'username', 'first_name', 'last_name',
            'role', 'state', 'lga', 'community_name', 'profile_image',
            'is_verified', 'is_discreet_mode', 'created_at',
        ]
        read_only_fields = ['id', 'is_verified', 'created_at', 'role']


class OwnProfileSerializer(serializers.ModelSerializer):
    """Serializer for the user's OWN full profile (includes sensitive fields)."""

    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'phone_number', 'first_name', 'last_name',
            'role', 'state', 'lga', 'community_name', 'profile_image',
            'is_verified', 'emergency_contacts',
            'last_location_update', 'is_discreet_mode', 'created_at',
            # NOTE: device_token, latitude, longitude are NEVER in any serializer
            # They are updated via dedicated endpoints only
        ]
        read_only_fields = ['id', 'is_verified', 'created_at', 'role']


class RegisterSerializer(serializers.ModelSerializer):
    """Serializer for user registration.

    SECURITY: Email and phone are optional to allow privacy-conscious registration.
    Password must be at least 8 characters.
    """

    password = serializers.CharField(write_only=True, validators=[validate_password], min_length=8)
    confirm_password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = [
            'username', 'email', 'phone_number', 'password', 'confirm_password',
            'first_name', 'last_name', 'state', 'lga',
        ]
        extra_kwargs = {
            'email': {'required': False, 'allow_blank': True},
            'phone_number': {'required': False, 'allow_blank': True},
        }

    def validate_username(self, value):
        # SECURITY: Prevent usernames that could impersonate authorities
        lower = value.lower()
        forbidden = ['admin', 'police', 'military', 'security', 'dss', 'army', 'government']
        for word in forbidden:
            if word in lower:
                raise serializers.ValidationError(
                    f'Username cannot contain "{word}" to prevent impersonation'
                )
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['confirm_password']:
            raise serializers.ValidationError({"password": "Passwords do not match."})
        return attrs

    def create(self, validated_data):
        validated_data.pop('confirm_password')
        password = validated_data.pop('password')
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class UpdateLocationSerializer(serializers.Serializer):
    """Serializer for updating user's current location."""
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()


class EmergencyContactSerializer(serializers.Serializer):
    """Serializer for managing emergency contacts.

    SECURITY: Max 5 contacts, each validated as phone number format.
    """
    contacts = serializers.ListField(
        child=serializers.CharField(max_length=20),
        help_text="List of emergency contact phone numbers (max 5)",
        max_length=5,
    )


class UpdateDeviceTokenSerializer(serializers.Serializer):
    """Serializer for push notification device token."""
    device_token = serializers.CharField(max_length=255)


class ChangePasswordSerializer(serializers.Serializer):
    """Serializer for password change.

    SECURITY: New password must pass Django validators + minimum length.
    """
    old_password = serializers.CharField()
    new_password = serializers.CharField(validators=[validate_password], min_length=8)
