# GuardianShield - Community Security Platform

A comprehensive Django + Flutter application to combat banditry and kidnapping in Nigeria through community-driven security technology.

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────┐
│                 GuardianShield System                │
│                                                      │
│  ┌──────────────┐     ┌────────────────────────┐    │
│  │  Flutter App  │────▶│   Django REST API      │    │
│  │ (Android/iOS) │◀────│   + Celery Workers     │    │
│  └──────────────┘     └──────────┬─────────────┘    │
│                                   │                  │
│  ┌──────────────┐     ┌──────────▼─────────────┐    │
│  │  USSD Gateway │────▶│   PostgreSQL + Redis   │    │
│  └──────────────┘     └────────────────────────┘    │
└─────────────────────────────────────────────────────┘
```

## 📱 5 Core Modules

### 1. Emergency SOS & Distress System
- Panic button with GPS tracking
- Audio recording & live streaming
- Travel check-in safety timer
- Shake-to-trigger SOS
- SMS/Push notification to emergency contacts

### 2. Crowdsourced Incident Mapping
- Anonymous incident reporting
- Real-time security heatmap
- Community corroboration system
- Safety zones (police, hospitals, military)
- Area risk scoring with trends

### 3. Missing Persons & Kidnapping Tracker
- Report missing/kidnapped persons
- Searchable public database
- Sighting report system with map
- Discreet negotiation logging
- Family support groups

### 4. Safe Route Navigator
- Risk-rated routes between cities
- Safe travel time recommendations
- Convoy coordination (group travel)
- Travel advisories & warnings
- Nearby road segment risk assessment

### 5. Community Watch Coordination
- Create/join community watch groups
- Patrol shift scheduling & check-ins
- Instant community alerts
- Inter-community messaging
- Evidence documentation

## 🚀 Quick Start

### Django Backend

```bash
# 1. Navigate to backend
cd guardian_shield

# 2. Create virtual environment
python3 -m venv venv
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run migrations
python manage.py migrate

# 5. Seed initial data
python manage.py shell < seed_data.py

# 6. Create superuser
python manage.py createsuperuser

# 7. Run development server
python manage.py runserver 0.0.0.0:8000
```

### Flutter Mobile App

```bash
# 1. Navigate to mobile app
cd guardian_shield_app

# 2. Install Flutter dependencies
flutter pub get

# 3. Run on connected device/emulator
flutter run

# 4. Build APK
flutter build apk --release

# 5. Build iOS
flutter build ios --release
```

## 📡 API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register/` | Register new user |
| POST | `/api/auth/login/` | Login (JWT) |
| POST | `/api/auth/refresh/` | Refresh token |
| GET | `/api/auth/profile/` | Get profile |
| POST | `/api/auth/update-location/` | Update GPS location |

### SOS Alerts
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/sos/trigger/` | Trigger SOS alert |
| GET | `/api/sos/alerts/` | List active alerts |
| POST | `/api/sos/alerts/{id}/location/` | Stream location |
| POST | `/api/sos/alerts/{id}/acknowledge/` | Acknowledge alert |
| POST | `/api/sos/alerts/{id}/resolve/` | Resolve alert |
| GET | `/api/sos/near-me/` | Nearby SOS alerts |

### Check-In System
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/sos/check-in/create/` | Create check-in |
| POST | `/api/sos/check-in/{id}/perform/` | Perform check-in |
| POST | `/api/sos/check-in/{id}/complete/` | Complete check-in |

### Incident Mapping
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/incidents/types/` | Incident categories |
| POST | `/api/incidents/report/` | Report incident |
| GET | `/api/incidents/list/` | List incidents |
| GET | `/api/incidents/map/` | Map data (bbox) |
| POST | `/api/incidents/corroborate/` | Corroborate report |
| GET | `/api/incidents/heatmap/` | Risk heatmap data |
| GET | `/api/incidents/safety-zones/` | Nearby safe zones |

### Missing Persons
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/missing/register/` | Report missing person |
| GET | `/api/missing/list/` | List missing persons |
| GET | `/api/missing/search/` | Search missing persons |
| POST | `/api/missing/sighting/report/` | Report sighting |
| GET | `/api/missing/{id}/sightings/map/` | Sighting map data |
| POST | `/api/missing/{id}/negotiation/create/` | Log negotiation |

### Safe Routes
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/routes/search/` | Search safe routes |
| GET | `/api/routes/segments/` | List road segments |
| GET | `/api/routes/segments/nearby/` | Nearby segments |
| GET | `/api/routes/convoys/` | List convoys |
| POST | `/api/routes/convoys/create/` | Create convoy |
| GET | `/api/routes/advisories/` | Travel advisories |

### Community Watch
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/community/create/` | Create community |
| GET | `/api/community/list/` | List communities |
| GET | `/api/community/nearby/` | Nearby communities |
| POST | `/api/community/{id}/join/` | Join community |
| POST | `/api/community/patrol/create/` | Schedule patrol |
| POST | `/api/community/alert/send/` | Send alert |
| POST | `/api/community/evidence/upload/` | Upload evidence |

## 🗄️ Database Models

### accounts (Custom User)
- Extended user with phone, state, LGA, role, emergency contacts, GPS location, device token, discreet mode

### sos (Emergency SOS)
- **SOSAlert**: Distress alerts with GPS, audio, route info
- **SOSLocationUpdate**: Real-time location streaming
- **CheckIn**: Travel safety timer system
- **SOSNotificationLog**: Notification delivery tracking

### incidents (Incident Mapping)
- **IncidentType**: Categories (kidnapping, banditry, robbery, etc.)
- **IncidentReport**: Crowdsourced reports with verification
- **IncidentCorroboration**: Confirm/dispute reports
- **SafetyZone**: Police, hospitals, military checkpoints
- **AreaRiskScore**: Grid-based risk calculation

### missing (Missing Persons)
- **MissingPerson**: Full missing person profiles
- **SightingReport**: Sighting reports with location
- **NegotiationLog**: Encrypted negotiation tracking
- **FamilySupportGroup**: Support network
- **GroupMembership**: Group membership management

### routes (Safe Routes)
- **RoadSegment**: Road segments with risk ratings
- **Route**: Complete routes from segments
- **Convoy**: Group travel coordination
- **TravelAdvisory**: Travel warnings & notices

### community (Community Watch)
- **Community**: Watch groups with geographic coverage
- **PatrolShift**: Scheduled patrol shifts
- **PatrolLog**: Patrol observations
- **CommunityAlert**: Priority-based alerts
- **InterCommunityMessage**: Cross-community communication
- **EvidenceDocument**: Legal evidence storage

## 🔧 Production Deployment

### Backend (Django)

```bash
# Using Gunicorn + Nginx
pip install gunicorn
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 4

# Or Docker
docker build -t guardian-shield-api .
docker run -p 8000:8000 guardian-shield-api
```

### Environment Variables
```
DJANGO_SECRET_KEY=your-secret-key
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=yourdomain.com
DATABASE_URL=postgres://user:pass@host:5432/dbname
CELERY_BROKER_URL=redis://localhost:6379/0
REDIS_URL=redis://localhost:6379/1
AT_API_KEY=africas-talking-api-key
AT_USERNAME=africas-talking-username
CORS_ALLOWED_ORIGINS=https://yourdomain.com
```

### Mobile App Configuration
1. Update `lib/config/app_config.dart` with your server URL
2. Set up Firebase project for push notifications
3. Configure Google Maps API key
4. Build and distribute via app stores

## ⚠️ Security Considerations

- **Data Encryption**: All sensitive data (negotiation logs, location data) should be encrypted at rest
- **Discreet Mode**: App can disguise itself to avoid detection by kidnappers
- **Anonymous Reporting**: No personal info required for incident reports
- **Secure Communication**: All API calls over HTTPS with JWT authentication
- **Data Minimization**: Only collect what's necessary for safety features

## 🤝 Contributing

This is an open-source project aimed at saving lives. Contributions welcome.

## 📄 License

MIT License - Free to use, modify, and distribute.
