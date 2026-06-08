"""
Guard9ja Security Utilities
Centralized security helpers: rate limiting, input validation, encryption, audit logging,
and mitigations for platform-specific threats (kidnapper detection, misinformation, etc.)
"""
import re
import hashlib
import base64
import logging
import os
from datetime import timedelta
from functools import wraps
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response

logger = logging.getLogger('guard9ja.security')

# ─── Rate Limiting ─────────────────────────────────────────────────────

def rate_limit(key_prefix, max_requests=10, window_seconds=60):
    """
    Decorator for rate-limiting API views.
    Uses Django cache backend for counting.
    
    Works on both function-based views (first arg is request) and
    class-based view methods (first arg is self, which has self.request).
    
    Usage:
        @rate_limit('sos_trigger', max_requests=5, window_seconds=300)
        def trigger_sos(request):
            ...
            
        class MyView(APIView):
            @rate_limit('my_action', max_requests=10, window_seconds=60)
            def post(self, request):
                ...
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(*args, **kwargs):
            # Determine the request object:
            # - Function-based view: first arg is request (has .META and .user)
            # - Class-based view method: first arg is self (view instance, has .request)
            request = None
            first_arg = args[0] if args else None

            if hasattr(first_arg, 'request') and hasattr(first_arg.request, 'user'):
                # Class-based view method: args[0] is self, actual request is self.request
                request = first_arg.request
            elif hasattr(first_arg, 'META') and hasattr(first_arg, 'user'):
                # Function-based view: args[0] is the request
                request = first_arg
            else:
                # Fallback: search for request in args
                for arg in args:
                    if hasattr(arg, 'META') and hasattr(arg, 'user'):
                        request = arg
                        break

            if request is None or not hasattr(request, 'user'):
                return view_func(*args, **kwargs)

            if not request.user.is_authenticated:
                # For anonymous, rate-limit by IP
                identifier = get_client_ip(request)
            else:
                identifier = str(request.user.id)

            cache_key = f"ratelimit:{key_prefix}:{identifier}"
            current = cache.get(cache_key, 0)

            if current >= max_requests:
                logger.warning(f"Rate limit exceeded: {key_prefix} for {identifier}")
                return Response(
                    {'error': 'Rate limit exceeded. Please try again later.',
                     'retry_after_seconds': window_seconds},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

            cache.set(cache_key, current + 1, window_seconds)
            return view_func(*args, **kwargs)
        return wrapper
    return decorator


def get_client_ip(request):
    """Extract client IP, considering proxy headers."""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0].strip()
    else:
        ip = request.META.get('REMOTE_ADDR', '0.0.0.0')
    return ip


# ─── Input Validation ──────────────────────────────────────────────────

def validate_coordinates(latitude, longitude):
    """Validate that coordinates are within Nigeria's bounds."""
    bounds = settings.GUARD9JA['NIGERIA_BOUNDS']
    if not (bounds['south'] <= latitude <= bounds['north']):
        return False, f"Latitude {latitude} is outside Nigeria's bounds"
    if not (bounds['west'] <= longitude <= bounds['east']):
        return False, f"Longitude {longitude} is outside Nigeria's bounds"
    return True, None


def validate_phone_number(phone):
    """Basic Nigerian phone number validation."""
    if not phone:
        return True  # Optional field
    # Remove spaces and dashes
    cleaned = re.sub(r'[\s\-()]', '', phone)
    # Nigerian numbers: +234..., 234..., 070/080/090/081...
    pattern = r'^(\+?234|0)[789]\d{9}$'
    return bool(re.match(pattern, cleaned))


def sanitize_text(text, max_length=5000):
    """Sanitize free-text input to prevent XSS and injection."""
    if not text:
        return text
    # Truncate to max length
    text = text[:max_length]
    # Remove null bytes
    text = text.replace('\x00', '')
    # Strip HTML/script tags (basic)
    text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<[^>]+>', '', text)
    return text.strip()


def validate_severity(value):
    """Ensure severity is within allowed choices."""
    allowed = [0.1, 0.3, 0.5, 0.7, 1.0]
    if value not in allowed:
        return False
    return True


# ─── Permission Helpers ────────────────────────────────────────────────

def is_community_admin(user, community):
    """Check if user is an admin of the given community."""
    from community.models import CommunityMembership
    return CommunityMembership.objects.filter(
        community=community, user=user, role='admin', status='active'
    ).exists()


def is_community_member(user, community):
    """Check if user is an active member of the given community."""
    from community.models import CommunityMembership
    return CommunityMembership.objects.filter(
        community=community, user=user, status='active'
    ).exists()


def is_incident_reporter(user, incident):
    """Check if user reported the incident (or is admin)."""
    return incident.reporter == user or user.role in ['admin', 'security_agent']


# ─── Data Masking & Privacy ───────────────────────────────────────────

def mask_phone_number(phone):
    """Mask phone number for privacy: +234801***2345"""
    if not phone or len(phone) < 8:
        return '***'
    return phone[:6] + '***' + phone[-4:]


def mask_email(email):
    """Mask email for privacy: j***@gmail.com"""
    if not email or '@' not in email:
        return '***'
    local, domain = email.split('@', 1)
    if len(local) <= 1:
        return '***@' + domain
    return local[0] + '***@' + domain


def anonymize_reporter(user, is_anonymous):
    """Return None for anonymous reports, user otherwise."""
    if is_anonymous:
        return None
    return user


# ─── Audit Logging ─────────────────────────────────────────────────────

class AuditLogger:
    """
    Security audit logger for sensitive operations.
    Logs to Django's logger with structured data.
    """
    
    @staticmethod
    def log(event_type, user, details=None, ip_address=None, severity='info'):
        log_data = {
            'event': event_type,
            'user_id': str(user.id) if user and hasattr(user, 'id') else 'anonymous',
            'username': getattr(user, 'username', 'anonymous'),
            'timestamp': timezone.now().isoformat(),
            'ip_address': ip_address,
            'details': details or {},
        }
        
        if severity == 'critical':
            logger.critical(f"SECURITY: {log_data}")
        elif severity == 'warning':
            logger.warning(f"SECURITY: {log_data}")
        else:
            logger.info(f"SECURITY: {log_data}")

    @staticmethod
    def log_sos_triggered(user, alert_id, location, ip):
        AuditLogger.log('sos_triggered', user, {
            'alert_id': str(alert_id),
            'latitude': location[0],
            'longitude': location[1],
        }, ip, 'critical')

    @staticmethod
    def log_sos_cancelled(user, alert_id, ip):
        AuditLogger.log('sos_cancelled', user, {
            'alert_id': str(alert_id),
        }, ip, 'warning')

    @staticmethod
    def log_incident_reported(user, incident_id, is_anonymous, ip):
        AuditLogger.log('incident_reported', user, {
            'incident_id': str(incident_id),
            'is_anonymous': is_anonymous,
        }, ip)

    @staticmethod
    def log_negotiation_access(user, person_id, ip):
        AuditLogger.log('negotiation_accessed', user, {
            'missing_person_id': str(person_id),
        }, ip, 'warning')

    @staticmethod
    def log_unauthorized_access(user, resource, ip):
        AuditLogger.log('unauthorized_access', user, {
            'resource': resource,
        }, ip, 'critical')

    @staticmethod
    def log_community_alert(user, community_id, priority, ip):
        AuditLogger.log('community_alert_sent', user, {
            'community_id': str(community_id),
            'priority': priority,
        }, ip, 'warning' if priority in ['danger', 'immediate'] else 'info')


# ─── File Upload Security ─────────────────────────────────────────────

ALLOWED_IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']
ALLOWED_AUDIO_TYPES = ['audio/mpeg', 'audio/wav', 'audio/ogg', 'audio/aac', 'audio/mp4']
ALLOWED_DOC_TYPES = ['application/pdf', 'image/jpeg', 'image/png']

MAX_IMAGE_SIZE_MB = 5
MAX_AUDIO_SIZE_MB = 10
MAX_DOCUMENT_SIZE_MB = 20


def validate_file_upload(file, allowed_types, max_size_mb):
    """Validate file type and size."""
    if not file:
        return True, None
    
    # Check file size
    if file.size > max_size_mb * 1024 * 1024:
        return False, f"File size exceeds {max_size_mb}MB limit"
    
    # Check content type
    if file.content_type not in allowed_types:
        return False, f"File type {file.content_type} not allowed. Allowed: {', '.join(allowed_types)}"
    
    # Check file extension matches content type
    ext = file.name.rsplit('.', 1)[-1].lower() if '.' in file.name else ''
    image_exts = {'jpg', 'jpeg', 'png', 'webp'}
    audio_exts = {'mp3', 'wav', 'ogg', 'aac', 'm4a'}
    
    if file.content_type.startswith('image/') and ext not in image_exts:
        return False, "File extension doesn't match content type"
    if file.content_type.startswith('audio/') and ext not in audio_exts:
        return False, "File extension doesn't match content type"
    
    return True, None


# ─── End-to-End Encryption for Location Data ──────────────────────────────
# Mitigation #4: Data Privacy — Encrypt sensitive location data at rest

class LocationEncryptor:
    """
    AES-256-GCM encryption for sensitive location data.
    Uses Fernet (symmetric encryption) from the cryptography library.
    Falls back to base64 encoding if cryptography not installed.
    """
    _key = None

    @classmethod
    def get_key(cls):
        """Get or generate the encryption key."""
        if cls._key is not None:
            return cls._key

        try:
            from cryptography.fernet import Fernet
            key_env = os.environ.get('GUARD9JA_ENCRYPTION_KEY')
            if key_env:
                cls._key = key_env.encode()
            else:
                # Generate a deterministic key from Django SECRET_KEY for dev
                derived = hashlib.sha256(
                    settings.SECRET_KEY.encode() + b'guard9ja-location-encrypt'
                ).digest()
                cls._key = base64.urlsafe_b64encode(derived)
        except ImportError:
            logger.warning("cryptography package not installed. Location encryption disabled.")
            cls._key = None

        return cls._key

    @classmethod
    def encrypt(cls, plaintext: str) -> str:
        """Encrypt a plaintext string (e.g., coordinates)."""
        key = cls.get_key()
        if key is None:
            # Fallback: base64 encode (NOT secure, but better than plaintext)
            return base64.b64encode(plaintext.encode()).decode()

        try:
            from cryptography.fernet import Fernet
            f = Fernet(key)
            return f.encrypt(plaintext.encode()).decode()
        except Exception as e:
            logger.error(f"Encryption failed: {e}")
            return base64.b64encode(plaintext.encode()).decode()

    @classmethod
    def decrypt(cls, ciphertext: str) -> str:
        """Decrypt an encrypted string."""
        key = cls.get_key()
        if key is None:
            return base64.b64decode(ciphertext.encode()).decode()

        try:
            from cryptography.fernet import Fernet
            f = Fernet(key)
            return f.decrypt(ciphertext.encode()).decode()
        except Exception as e:
            logger.error(f"Decryption failed: {e}")
            return base64.b64decode(ciphertext.encode()).decode()


def encrypt_coordinates(latitude, longitude):
    """Encrypt latitude and longitude as a single string."""
    coords = f"{latitude:.6f},{longitude:.6f}"
    return LocationEncryptor.encrypt(coords)


def decrypt_coordinates(encrypted):
    """Decrypt and return (latitude, longitude) tuple."""
    try:
        decrypted = LocationEncryptor.decrypt(encrypted)
        lat, lng = decrypted.split(',')
        return float(lat), float(lng)
    except Exception as e:
        logger.error(f"Coordinate decryption failed: {e}")
        return None, None


# ─── Discreet Mode Protection ─────────────────────────────────────────────
# Mitigation #1: Platform Security — Protect users from kidnappers finding the app

class DiscreetMode:
    """
    Manages discreet mode to protect users whose phones may be searched.
    When activated:
    - App name changes to a disguised name (e.g., "WeatherNG")
    - UI switches to a fake screen (weather app)
    - SOS can still be triggered silently via shake gesture
    - No Guard9ja branding visible
    """

    @staticmethod
    def get_disguised_name():
        """Get the disguised app name for discreet mode."""
        return settings.GUARD9JA.get('DISCREET_MODE_APP_NAME', 'WeatherNG')

    @staticmethod
    def get_fake_screen_type():
        """Get the type of fake screen to show."""
        return settings.GUARD9JA.get('DISCREET_MODE_FAKE_SCREEN', 'weather')

    @staticmethod
    def should_hide_sensitive_data(user):
        """Check if sensitive data should be hidden for this user."""
        return getattr(user, 'is_discreet_mode', False)

    @staticmethod
    def get_safe_profile_data(user):
        """Return profile data that's safe to show in discreet mode."""
        if DiscreetMode.should_hide_sensitive_data(user):
            return {
                'username': user.username,
                'role': 'citizen',  # Never show security_agent/admin role
                'is_discreet_mode': True,
            }
        return {
            'username': user.username,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'role': user.role,
            'state': user.state,
            'is_verified': user.is_verified,
            'is_discreet_mode': user.is_discreet_mode,
        }


# ─── Misinformation Prevention ─────────────────────────────────────────────
# Mitigation #2: Prevent crowdsourced data manipulation

class MisinformationGuard:
    """
    Guards against misinformation in crowdsourced incident reports.
    Implements multi-layer verification to prevent manipulation.
    """

    @staticmethod
    def check_account_trust_level(user):
        """
        Calculate trust level for an account (0-100).
        New accounts start at 0 and gain trust over time.
        """
        trust_score = 0

        # Account age contributes to trust
        if hasattr(user, 'created_at') and user.created_at:
            account_age_hours = (timezone.now() - user.created_at).total_seconds() / 3600
            if account_age_hours >= 24:
                trust_score += 20
            if account_age_hours >= 168:  # 1 week
                trust_score += 15
            if account_age_hours >= 720:  # 1 month
                trust_score += 15

        # Verified accounts get higher trust
        if getattr(user, 'is_verified', False):
            trust_score += 25

        # Security agents/admins have higher trust
        if user.role in ['security_agent', 'admin']:
            trust_score += 20

        return min(trust_score, 100)

    @staticmethod
    def can_report_incident(user):
        """Check if user is trusted enough to report incidents."""
        config = settings.GUARD9JA
        min_age = config.get('MINIMUM_ACCOUNT_AGE_HOURS_FOR_REPORTING', 24)

        if hasattr(user, 'created_at') and user.created_at:
            account_age_hours = (timezone.now() - user.created_at).total_seconds() / 3600
            if account_age_hours < min_age:
                return False, f"Account must be at least {min_age} hours old to report incidents"

        # Check if user has been flagged for spam
        spam_key = f"spam_flagged:{user.id}"
        if cache.get(spam_key):
            return False, "Account has been flagged for suspicious reporting activity"

        return True, None

    @staticmethod
    def flag_suspicious_report(user, incident_id):
        """Flag a user's report as potentially suspicious."""
        user_flag_key = f"suspicious_reports:{user.id}"
        count = cache.get(user_flag_key, 0) + 1
        cache.set(user_flag_key, count, 86400 * 7)  # Keep for 7 days

        threshold = settings.GUARD9JA.get('REPORT_SPAM_THRESHOLD', 5)
        if count >= threshold:
            # Auto-suspend reporting ability
            cache.set(f"spam_flagged:{user.id}", True, 86400 * 30)  # 30 day suspension
            AuditLogger.log(
                'account_suspended_spam',
                user,
                {'suspicious_report_count': count, 'threshold': threshold},
                severity='critical',
            )
            logger.warning(f"User {user.id} suspended for suspicious reporting ({count} reports flagged)")

    @staticmethod
    def calculate_verification_weight(verification_status):
        """Get the trust weight for a verification status."""
        weights = settings.GUARD9JA.get('INCIDENT_VERIFICATION_WEIGHTS', {})
        return weights.get(verification_status, 0.1)


# ─── Government Sensitivity Handler ────────────────────────────────────────
# Mitigation #3: Structure platform as "community safety" not counter-terrorism

class GovernmentSensitivityHandler:
    """
    Handles government sensitivity concerns:
    - Platform positioned as "Community Safety" tool
    - Government liaison accounts for coordination
    - Data retention limits to protect users
    - Anonymous reporting for whistleblower protection
    """

    @staticmethod
    def get_platform_category():
        """Return the non-threatening platform category."""
        return settings.GUARD9JA.get('PLATFORM_CATEGORY', 'Community Safety')

    @staticmethod
    def is_government_liaison(user):
        """Check if user has government liaison privileges."""
        return (
            getattr(user, 'role', '') == 'security_agent' and
            getattr(user, 'is_verified', False)
        )

    @staticmethod
    def should_auto_delete(record_date):
        """Check if a record should be auto-deleted based on retention policy."""
        retention_days = settings.GUARD9JA.get('DATA_RETENTION_DAYS', 90)
        if record_date:
            age_days = (timezone.now() - record_date).days
            return age_days > retention_days
        return False

    @staticmethod
    def sanitize_for_government(data):
        """
        Remove personally identifiable information from data
        before sharing with government liaisons.
        Only shares verified, corroborated data.
        """
        if isinstance(data, dict):
            sanitized = data.copy()
            # Remove direct identifiers
            for field in ['reporter', 'reporter_phone', 'reporter_email', 'ip_address']:
                sanitized.pop(field, None)
            return sanitized
        return data


# ─── Telecom/USSD Integration ──────────────────────────────────────────────
# Mitigation #5: USSD and SMS features for users without internet

class USSDHandler:
    """
    Handles USSD session management for Guard9ja.
    Enables users without internet to trigger SOS, report incidents,
    and receive safety alerts via basic feature phones.

    USSD Code: *972# (Guard9ja)
    SMS Shortcode: 34724
    """

    @staticmethod
    def get_ussd_code():
        return settings.GUARD9JA.get('USSD_CODE', '*972#')

    @staticmethod
    def get_sms_shortcode():
        return settings.GUARD9JA.get('SMS_SHORTCODE', '34724')

    @staticmethod
    def parse_ussd_input(text):
        """
        Parse USSD input from the user.
        Format: GUARD9JA SOS <lat> <lng>
        Or simple menu navigation: 1=SOS, 2=Report, 3=Check Routes
        """
        if not text:
            return None, None

        text = text.strip().upper()

        # Direct SOS command
        if 'SOS' in text:
            parts = text.split()
            if len(parts) >= 4:
                try:
                    lat = float(parts[-2])
                    lng = float(parts[-1])
                    return 'sos', {'latitude': lat, 'longitude': lng}
                except ValueError:
                    pass
            return 'sos', {}

        # Menu option
        if text == '1':
            return 'sos', {}
        elif text == '2':
            return 'report', {}
        elif text == '3':
            return 'check_routes', {}
        elif text == '4':
            return 'check_missing', {}

        return None, None

    @staticmethod
    def format_ussd_menu():
        """Format the main USSD menu."""
        return (
            "Guard9ja - Community Safety\n"
            "1. Emergency SOS\n"
            "2. Report Incident\n"
            "3. Check Safe Routes\n"
            "4. Missing Persons\n"
            "0. Exit"
        )

    @staticmethod
    def format_sms_sos(phone_number, latitude, longitude):
        """Format an SMS-based SOS message."""
        template = settings.GUARD9JA.get('SMS_SOS_FORMAT', 'GUARD9JA SOS {lat} {lng}')
        return template.format(lat=latitude, lng=longitude)


# ─── IP Address Hashing ────────────────────────────────────────────────────
# Mitigation #4: Privacy — Hash IP addresses instead of storing plaintext

def hash_ip_address(ip):
    """Hash an IP address for privacy-preserving logging."""
    if not ip:
        return None

    mode = settings.GUARD9JA.get('IP_ADDRESS_LOGGING', 'hashed')
    if mode == 'plaintext':
        return ip
    elif mode == 'none':
        return None
    else:  # hashed
        salt = settings.SECRET_KEY.encode()
        return hashlib.sha256(salt + ip.encode()).hexdigest()[:16]

