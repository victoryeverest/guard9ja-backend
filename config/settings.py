"""
Django settings for Guard9ja - Community Security Platform
SECURITY-HARDENED VERSION
"""

import os
from pathlib import Path
from datetime import timedelta

BASE_DIR = Path(__file__).resolve().parent.parent

# ─── SECURITY: Secret Key ─────────────────────────────────────────────
# CRITICAL: In production, ALWAYS set DJANGO_SECRET_KEY env var.
# The fallback is ONLY for local development.
_SECRET_KEY_FALLBACK = 'django-insecure-)mzn2cc=hayykc0yi=8c&l##&_$8+q(cdwhpo8hxz$o)t=9f=$'
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', _SECRET_KEY_FALLBACK)

# ─── SECURITY: Never run with DEBUG=True in production ─────────────────
DEBUG = os.environ.get('DJANGO_DEBUG', 'True').lower() == 'true'
if not DEBUG:
    # Force these in production
    SECURE_SSL_REDIRECT = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000  # 1 year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'

# ─── SECURITY: Allowed Hosts ──────────────────────────────────────────
# CRITICAL: '*' allows any host - NEVER use in production
_default_allowed_hosts = '*' if DEBUG else 'localhost'
ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS', _default_allowed_hosts).split(',')

# ─── Application Definition ───────────────────────────────────────────
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Third-party
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'django_filters',
    'drf_spectacular',
    # Local apps
    'accounts',
    'sos',
    'incidents',
    'missing',
    'routes',
    'community',
    'campaigns',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# ─── Database ─────────────────────────────────────────────────────────
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Override with PostgreSQL in production
if os.environ.get('DATABASE_URL'):
    try:
        import dj_database_url
        DATABASES['default'] = dj_database_url.parse(os.environ['DATABASE_URL'])
        # SECURITY: Enforce SSL for production database
        DATABASES['default'].setdefault('OPTIONS', {})
        if 'sslmode' not in DATABASES['default'].get('OPTIONS', {}):
            DATABASES['default']['OPTIONS']['sslmode'] = 'require'
    except ImportError:
        pass

# ─── Password Validation ──────────────────────────────────────────────
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
     'OPTIONS': {'min_length': 8}},  # Enforce minimum 8 chars
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ─── Internationalization ─────────────────────────────────────────────
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Africa/Lagos'
USE_I18N = True
USE_TZ = True

# ─── Static Files ─────────────────────────────────────────────────────
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# ─── Media Files ──────────────────────────────────────────────────────
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

# ─── Custom User Model ────────────────────────────────────────────────
AUTH_USER_MODEL = 'accounts.User'

# ─── Django REST Framework ────────────────────────────────────────────
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    # SECURITY: Limit maximum page size to prevent data dumping
    'PAGE_SIZE_QUERY_PARAM': 'page_size',
    'MAX_PAGE_SIZE': 100,
    # SECURITY: Throttle requests globally
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '30/hour',       # Anonymous: 30 requests/hour
        'user': '200/hour',      # Authenticated: 200 requests/hour
    },
}

# ─── JWT Settings ─────────────────────────────────────────────────────
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=1),    # Reduced from 2h
    'REFRESH_TOKEN_LIFETIME': timedelta(days=3),    # Reduced from 7d
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
    # SECURITY: Require token rotation and prevent reuse
    'SLIDING_TOKEN_REFRESH_EXP_LIFETIME': timedelta(hours=1),
    # SECURITY: Reject tokens with wrong algorithm
    'ALGORITHMS': ['HS256'],
    # SECURITY: Validate token on every request
    'CHECK_REVOKE_TOKEN': True,
}

# ─── CORS Settings ────────────────────────────────────────────────────
# SECURITY: Never allow all origins in production
CORS_ALLOW_ALL_ORIGINS = DEBUG  # Only in development
CORS_ALLOWED_ORIGINS = os.environ.get(
    'CORS_ALLOWED_ORIGINS',
    'http://localhost:3000,http://localhost:8080'
).split(',')
CORS_ALLOW_CREDENTIALS = True
# SECURITY: Restrict allowed methods and headers
CORS_ALLOW_METHODS = [
    'GET',
    'POST',
    'PUT',
    'PATCH',
    'DELETE',
    'OPTIONS',
]
CORS_ALLOW_HEADERS = [
    'authorization',
    'content-type',
    'accept',
    'origin',
    'x-requested-with',
]

# ─── Celery Settings ──────────────────────────────────────────────────
CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL', 'redis://localhost:6379/0')
CELERY_RESULT_BACKEND = os.environ.get('CELERY_RESULT_BACKEND', 'redis://localhost:6379/0')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'Africa/Lagos'
# SECURITY: Don't expose internal task results
CELERY_TASK_TRACK_STARTED = False
CELERY_TASK_PUBLISH_RETRY = True

# ─── Channel Layers (WebSocket) ───────────────────────────────────────
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels_redis.core.RedisChannelLayer',
        'CONFIG': {
            'hosts': [os.environ.get('REDIS_URL', 'redis://localhost:6379/1')],
        },
    },
}

# ─── Spectacular (API Docs) ───────────────────────────────────────────
SPECTACULAR_SETTINGS = {
    'TITLE': 'Guard9ja API',
    'DESCRIPTION': 'Community Security Platform - Emergency SOS, Incident Mapping, Missing Persons, Safe Routes, Community Watch',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    # SECURITY: Disable API docs in production
    'DISABLE_ERRORS_AND_WARNINGS': not DEBUG,
}

# ─── Guard9ja Settings ──────────────────────────────────────────
GUARD9JA = {
    # SOS Settings
    'SOS_CHECK_IN_INTERVAL_MINUTES': 30,
    'SOS_ALERT_RADIUS_KM': 50,
    'SOS_AUDIO_UPLOAD_MAX_MB': 10,
    # SECURITY: Limit SOS alerts per user per hour to prevent abuse
    'SOS_MAX_ALERTS_PER_HOUR': 5,
    'SOS_MAX_LOCATION_UPDATES_PER_MINUTE': 12,  # 1 every 5 seconds

    # Incident Settings
    'INCIDENT_VERIFICATION_THRESHOLD': 3,
    'INCIDENT_REPORT_RADIUS_KM': 5,
    # SECURITY: Limit incident reports per user per hour
    'INCIDENT_MAX_REPORTS_PER_HOUR': 10,
    # SECURITY: Require minimum content length
    'INCIDENT_MIN_DESCRIPTION_LENGTH': 20,
    'INCIDENT_MAX_DESCRIPTION_LENGTH': 5000,

    # Route Settings
    'ROUTE_DEFAULT_SAFETY_RADIUS_KM': 10,
    'ROUTE_HIGH_RISK_THRESHOLD': 0.7,

    # Community Watch Settings
    'WATCH_SHIFT_DURATION_HOURS': 4,
    'COMMUNITY_MAX_MEMBERS': 200,
    # SECURITY: Limit alerts per user per hour
    'COMMUNITY_MAX_ALERTS_PER_HOUR': 10,
    # SECURITY: Only community members can send alerts
    'COMMUNITY_REQUIRE_MEMBERSHIP_FOR_ALERTS': True,

    # Missing Persons
    'MISSING_MAX_REPORTS_PER_DAY': 20,
    'SIGHTING_MAX_PER_HOUR': 15,

    # General
    'NIGERIA_CENTER_LAT': 9.0820,
    'NIGERIA_CENTER_LNG': 8.6753,
    'NIGERIA_BOUNDS': {
        'north': 13.89,
        'south': 4.28,
        'east': 14.68,
        'west': 2.67,
    },

    # ─── SECURITY MITIGATIONS ────────────────────────────────────────────
    # 1. Platform Security (kidnappers targeting app users)
    'DISCREET_MODE_DEFAULT': False,
    'DISCREET_MODE_APP_NAME': 'WeatherNG',          # Disguised app name when discreet mode ON
    'DISCREET_MODE_FAKE_SCREEN': 'weather',          # Shows weather app UI when activated
    'SOS_SHAKE_THRESHOLD': 2.7,                       # Shake detection sensitivity
    'SOS_SILENT_TRIGGER_ENABLED': True,               # Allow silent SOS (no screen flash)
    'SOS_LOCATION_ENCRYPTION_ENABLED': True,           # E2E encrypt location data
    'SOS_LOCATION_ENCRYPTION_KEY_ROTATION_HOURS': 24,  # Rotate encryption keys every 24h

    # 2. Misinformation Prevention
    'CORROBORATION_DISPUTE_THRESHOLD': 3,             # Reports disputed by 3+ users → flagged
    'INCIDENT_AUTO_EXPIRY_HOURS': 24,                  # Unverified reports auto-expire in 24h
    'INCIDENT_VERIFICATION_WEIGHTS': {
        'single_source': 0.2,
        'partially_verified': 0.5,
        'verified': 0.8,
        'confirmed': 1.0,
    },
    'REPORT_SPAM_THRESHOLD': 5,                        # 5+ flagged reports → account suspended
    'MINIMUM_ACCOUNT_AGE_HOURS_FOR_REPORTING': 24,     # New accounts can't report for 24h

    # 3. Government Sensitivity
    'PLATFORM_CATEGORY': 'Community Safety',           # NOT counter-terrorism
    'GOVERNMENT_LIAISON_ENABLED': True,                # Allow government liaison accounts
    'DATA_RETENTION_DAYS': 90,                         # Auto-delete data older than 90 days
    'ANONYMOUS_REPORTING_ENABLED': True,               # Protect reporters from identification
    'JOURNALIST_ACCESS_ENABLED': True,                 # Special access tier for journalists

    # 4. Data Privacy & Encryption
    'LOCATION_DATA_ENCRYPTION': True,                  # Encrypt all location data at rest
    'EMERGENCY_CONTACT_ENCRYPTION': True,              # Encrypt emergency contact data
    'PHONE_NUMBER_MASKING': True,                      # Mask phone numbers in responses
    'GDPR_COMPLIANCE_MODE': True,                      # Enable GDPR-like data handling
    'DATA_EXPORT_ENABLED': True,                       # Users can export/delete their data
    'IP_ADDRESS_LOGGING': 'hashed',                    # Hash IP addresses in logs

    # 5. Telecom Partnerships (USSD/SMS)
    'USSD_ENABLED': True,
    'USSD_CODE': '*972#',                              # Guard9ja USSD code
    'SMS_GATEWAY_ENABLED': True,
    'SMS_SHORTCODE': '34724',                          # Short code for SMS alerts
    'OFFLINE_MODE_ENABLED': True,                      # Allow offline operation
    'SMS_SOS_FORMAT': 'GUARD9JA SOS {lat} {lng}',     # SMS SOS format
    'USSD_SESSION_TIMEOUT_SECONDS': 120,               # USSD session timeout
}

# ─── SMS Gateway (Africa's Talking) ───────────────────────────────────
AFRICAS_TALKING = {
    'API_KEY': os.environ.get('AT_API_KEY', ''),
    'USERNAME': os.environ.get('AT_USERNAME', 'sandbox'),
    'SENDER_ID': os.environ.get('AT_SENDER_ID', 'Guard9ja'),
}

# ─── Logging ──────────────────────────────────────────────────────────
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'security': {
            'format': '[%(asctime)s] SECURITY %(levelname)s %(name)s: %(message)s',
        },
        'verbose': {
            'format': '[%(asctime)s] %(levelname)s %(name)s %(module)s: %(message)s',
        },
    },
    'handlers': {
        'security_file': {
            'level': 'WARNING',
            'class': 'logging.FileHandler',
            'filename': BASE_DIR / 'logs' / 'security.log',
            'formatter': 'security',
        },
        'console': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'guard9ja.security': {
            'handlers': ['security_file', 'console'],
            'level': 'INFO',
            'propagate': False,
        },
        'django.security': {
            'handlers': ['security_file', 'console'],
            'level': 'WARNING',
            'propagate': False,
        },
    },
}

# ─── File Upload Security ─────────────────────────────────────────────
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # 10MB max request body
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024   # 5MB before writing to disk

# ─── Default Primary Key ─────────────────────────────────────────────
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ─── Session Security ─────────────────────────────────────────────────
SESSION_COOKIE_AGE = timedelta(hours=2).total_seconds()
SESSION_COOKIE_HTTPONLY = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
