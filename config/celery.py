"""
Celery configuration for Guard9ja background tasks
"""
import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('guard9ja')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()


@app.task(bind=True, max_retries=3)
def send_sos_notifications(self, alert_id):
    """Send SOS notifications to emergency contacts and nearby users."""
    from sos.models import SOSAlert
    try:
        alert = SOSAlert.objects.get(id=alert_id)
        # Send SMS to emergency contacts
        # Send push notifications to nearby users
        # Send email notifications
        # Log all notifications
        pass
    except SOSAlert.DoesNotExist:
        pass


@app.task(bind=True, max_retries=3)
def check_expired_check_ins(self):
    """Periodic task: check for expired check-ins and trigger SOS."""
    from sos.models import CheckIn
    from django.utils import timezone

    expired = CheckIn.objects.filter(
        status='pending',
        next_check_in_at__lt=timezone.now(),
    )
    for check_in in expired:
        check_in.status = 'expired'
        check_in.save(update_fields=['status'])
        # Auto-trigger SOS
        # Notify emergency contacts


@app.task(bind=True, max_retries=3)
def calculate_area_risk_scores(self):
    """Periodic task: recalculate risk scores for all grid areas."""
    from incidents.models import IncidentReport, AreaRiskScore
    from django.utils import timezone
    from datetime import timedelta

    now = timezone.now()
    thirty_days_ago = now - timedelta(days=30)
    seven_days_ago = now - timedelta(days=7)

    # Group incidents by grid cell (rounded to 0.1 degree)
    incidents = IncidentReport.objects.filter(
        created_at__gte=thirty_days_ago,
        status='active',
    )

    grid_data = {}
    for incident in incidents:
        key = (round(incident.latitude, 1), round(incident.longitude, 1))
        if key not in grid_data:
            grid_data[key] = {'total_30d': 0, 'total_7d': 0, 'max_severity': 0}
        grid_data[key]['total_30d'] += 1
        if incident.created_at >= seven_days_ago:
            grid_data[key]['total_7d'] += 1
        grid_data[key]['max_severity'] = max(
            grid_data[key]['max_severity'], incident.severity
        )

    for (lat, lng), data in grid_data.items():
        risk_score = min(1.0, (data['total_30d'] * 0.05) + (data['max_severity'] * 0.3))
        if data['total_7d'] > data['total_30d'] * 0.5:
            trend = 'increasing'
        elif data['total_7d'] < data['total_30d'] * 0.2:
            trend = 'decreasing'
        else:
            trend = 'stable'

        AreaRiskScore.objects.update_or_create(
            grid_cell_lat=lat,
            grid_cell_lng=lng,
            defaults={
                'risk_score': risk_score,
                'incident_count_7d': data['total_7d'],
                'incident_count_30d': data['total_30d'],
                'trend': trend,
            }
        )


@app.task(bind=True, max_retries=3)
def send_sms_notification(self, phone_number, message):
    """Send SMS notification via Africa's Talking."""
    # TODO: Integrate with Africa's Talking API
    pass


@app.task(bind=True, max_retries=3)
def send_push_notification(self, device_token, title, body, data=None):
    """Send push notification via FCM/APNs."""
    # TODO: Integrate with Firebase Cloud Messaging
    pass


@app.task(bind=True, max_retries=3)
def analyze_negotiation_patterns(self, missing_person_id):
    """Analyze negotiation communication patterns for a kidnapping case."""
    from missing.models import NegotiationLog
    # TODO: Voice fingerprint comparison
    # TODO: Phone number pattern analysis
    # TODO: Cell tower geolocation analysis
    # TODO: Ransom demand trend analysis
    pass


@app.task(bind=True, max_retries=3)
def notify_nearby_users(self, latitude, longitude, radius_km, alert_type, message):
    """Send notifications to users within a radius of an incident."""
    from accounts.models import User
    from geopy.distance import geodesic

    users = User.objects.filter(
        latitude__isnull=False,
        longitude__isnull=False,
    )

    for user in users:
        distance = geodesic(
            (latitude, longitude),
            (user.latitude, user.longitude),
        ).km
        if distance <= radius_km and user.device_token:
            send_push_notification.delay(
                user.device_token,
                f"Nearby {alert_type}",
                message,
            )


@app.task(bind=True, max_retries=3)
def update_road_segment_risk(self, segment_id):
    """Update the risk score of a road segment based on recent incidents."""
    from routes.models import RoadSegment
    from incidents.models import IncidentReport
    from django.utils import timezone
    from datetime import timedelta

    try:
        segment = RoadSegment.objects.get(id=segment_id)
    except RoadSegment.DoesNotExist:
        return

    now = timezone.now()
    thirty_days = now - timedelta(days=30)
    ninety_days = now - timedelta(days=90)

    # Count incidents near this segment
    nearby_incidents_30d = IncidentReport.objects.filter(
        status='active',
        created_at__gte=thirty_days,
        latitude__gte=min(segment.start_latitude, segment.end_latitude) - 0.05,
        latitude__lte=max(segment.start_latitude, segment.end_latitude) + 0.05,
        longitude__gte=min(segment.start_longitude, segment.end_longitude) - 0.05,
        longitude__lte=max(segment.start_longitude, segment.end_longitude) + 0.05,
    ).count()

    nearby_incidents_90d = IncidentReport.objects.filter(
        status='active',
        created_at__gte=ninety_days,
        latitude__gte=min(segment.start_latitude, segment.end_latitude) - 0.05,
        latitude__lte=max(segment.start_latitude, segment.end_latitude) + 0.05,
        longitude__gte=min(segment.start_longitude, segment.end_longitude) - 0.05,
        longitude__lte=max(segment.start_longitude, segment.end_longitude) + 0.05,
    ).count()

    segment.incident_count_30d = nearby_incidents_30d
    segment.incident_count_90d = nearby_incidents_90d
    segment.risk_score = min(1.0, nearby_incidents_30d * 0.1)
    segment.save()
