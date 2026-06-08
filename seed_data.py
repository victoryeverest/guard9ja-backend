#!/usr/bin/env python3
"""
Seed the database with initial data for Guard9ja.
Run with: python3 manage.py shell < seed_data.py
or: python3 manage.py shell
>>> exec(open('seed_data.py').read())
"""

from incidents.models import IncidentType, SafetyZone
from routes.models import RoadSegment, Route, RouteSegment, TravelAdvisory
from accounts.models import User

# ─── Incident Types ────────────────────────────────────────────────────
print("Creating incident types...")

incident_types = [
    {"name": "Kidnapping", "description": "Abduction of persons for ransom", "icon": "person_remove", "severity_default": 0.7},
    {"name": "Banditry", "description": "Armed robbery and attacks by bandits", "icon": "warning", "severity_default": 0.6},
    {"name": "Armed Robbery", "description": "Robbery at gunpoint", "icon": "security", "severity_default": 0.5},
    {"name": "Suspicious Activity", "description": "Unusual or suspicious movements", "icon": "visibility", "severity_default": 0.2},
    {"name": "Cattle Rustling", "description": "Theft of livestock by armed groups", "icon": "agriculture", "severity_default": 0.4},
    {"name": "Community Attack", "description": "Mass attack on a community", "icon": "crisis_alert", "severity_default": 0.9},
    {"name": "Road Block", "description": "Illegal roadblock by armed individuals", "icon": "block", "severity_default": 0.5},
    {"name": "Carjacking", "description": "Forcible theft of vehicles", "icon": "directions_car", "severity_default": 0.5},
    {"name": "Missing Person", "description": "Person whose whereabouts are unknown", "icon": "person_search", "severity_default": 0.4},
    {"name": "Gunshots", "description": "Gunfire heard in the area", "icon": "notifications_active", "severity_default": 0.6},
]

for it in incident_types:
    IncidentType.objects.get_or_create(name=it["name"], defaults=it)
print(f"Created {len(incident_types)} incident types")


# ─── Safety Zones ──────────────────────────────────────────────────────
print("Creating safety zones...")

safety_zones = [
    {"name": "Abuja Central Police Station", "zone_type": "police_station", "latitude": 9.0579, "longitude": 7.4951, "is_24_hours": True, "verified": True},
    {"name": "Kaduna Police HQ", "zone_type": "police_station", "latitude": 10.5222, "longitude": 7.4383, "is_24_hours": True, "verified": True},
    {"name": "Zuma Rock Military Checkpoint", "zone_type": "military_checkpoint", "latitude": 9.0820, "longitude": 7.2570, "is_24_hours": True, "verified": True},
    {"name": "National Hospital Abuja", "zone_type": "hospital", "latitude": 9.0490, "longitude": 7.4690, "is_24_hours": True, "verified": True},
    {"name": "Barau Dikko Hospital Kaduna", "zone_type": "hospital", "latitude": 10.5100, "longitude": 7.4150, "is_24_hours": True, "verified": True},
    {"name": "Gwarimpa Community Safe House", "zone_type": "safe_house", "latitude": 9.1070, "longitude": 7.4130, "is_24_hours": False, "verified": True},
    {"name": "Mararaba Market Area", "zone_type": "population_center", "latitude": 9.0080, "longitude": 7.5460, "is_24_hours": False, "verified": True},
]

for sz in safety_zones:
    SafetyZone.objects.get_or_create(name=sz["name"], defaults=sz)
print(f"Created {len(safety_zones)} safety zones")


# ─── Road Segments (Known Routes) ─────────────────────────────────────
print("Creating road segments...")

road_segments = [
    {
        "name": "Abuja-Kaduna Expressway",
        "segment_start": "Zuba, FCT Abuja",
        "segment_end": "Kaduna City",
        "start_latitude": 9.0750, "start_longitude": 7.2360,
        "end_latitude": 10.5222, "end_longitude": 7.4383,
        "risk_level": "extreme_risk",
        "risk_score": 0.85,
        "distance_km": 196,
        "estimated_time_minutes": 180,
        "safe_travel_hours": [[6, 9]],
        "dangerous_hours": [[18, 6]],
        "state": "Kaduna",
    },
    {
        "name": "Birnin-Gwari Road",
        "segment_start": "Kaduna City",
        "segment_end": "Birnin-Gwari",
        "start_latitude": 10.5222, "start_longitude": 7.4383,
        "end_latitude": 10.4333, "end_longitude": 6.5667,
        "risk_level": "high_risk",
        "risk_score": 0.75,
        "distance_km": 120,
        "estimated_time_minutes": 150,
        "safe_travel_hours": [[7, 11]],
        "dangerous_hours": [[16, 7]],
        "state": "Kaduna",
    },
    {
        "name": "Zamfara - Sokoto Road",
        "segment_start": "Gusau, Zamfara",
        "segment_end": "Sokoto City",
        "start_latitude": 12.1628, "start_longitude": 6.6667,
        "end_latitude": 13.0622, "end_longitude": 5.2339,
        "risk_level": "high_risk",
        "risk_score": 0.70,
        "distance_km": 155,
        "estimated_time_minutes": 160,
        "safe_travel_hours": [[8, 12]],
        "dangerous_hours": [[17, 7]],
        "state": "Zamfara",
    },
    {
        "name": "Lagos - Ibadan Expressway",
        "segment_start": "Lagos",
        "segment_end": "Ibadan",
        "start_latitude": 6.5244, "start_longitude": 3.3792,
        "end_latitude": 7.3775, "end_longitude": 3.9470,
        "risk_level": "low_risk",
        "risk_score": 0.15,
        "distance_km": 128,
        "estimated_time_minutes": 120,
        "safe_travel_hours": [[6, 21]],
        "dangerous_hours": [[0, 5]],
        "state": "Oyo",
    },
    {
        "name": "Abuja - Lokoja Road",
        "segment_start": "Gwagwalada, FCT",
        "segment_end": "Lokoja, Kogi",
        "start_latitude": 8.9500, "start_longitude": 7.0800,
        "end_latitude": 7.8024, "end_longitude": 6.7330,
        "risk_level": "medium_risk",
        "risk_score": 0.45,
        "distance_km": 170,
        "estimated_time_minutes": 165,
        "safe_travel_hours": [[6, 16]],
        "dangerous_hours": [[19, 5]],
        "state": "Kogi",
    },
]

for rs in road_segments:
    RoadSegment.objects.get_or_create(name=rs["name"], defaults=rs)
print(f"Created {len(road_segments)} road segments")


# ─── Travel Advisories ────────────────────────────────────────────────
print("Creating travel advisories...")

advisories = [
    {
        "title": "AVOID: Abuja-Kaduna Expressway Night Travel",
        "description": "Multiple kidnappings and attacks reported between 7PM and 5AM. Armed groups frequently set up roadblocks. Do NOT travel this route at night under any circumstances.",
        "advisory_type": "avoid",
        "is_active": True,
    },
    {
        "title": "CAUTION: Birnin-Gwari Axis",
        "description": "High frequency of bandit attacks. If travel is necessary, use convoy and travel during daylight hours only (7AM-11AM recommended).",
        "advisory_type": "caution",
        "is_active": True,
    },
    {
        "title": "Military Operation in Sambisa Area",
        "description": "Ongoing military operations against Boko Haram in the Sambisa Forest area. Civilians should avoid the entire Bama-Konduga axis until further notice.",
        "advisory_type": "military_operation",
        "is_active": True,
    },
]

for adv in advisories:
    TravelAdvisory.objects.get_or_create(title=adv["title"], defaults=adv)
print(f"Created {len(advisories)} advisories")

print("\n✅ Seed data created successfully!")
