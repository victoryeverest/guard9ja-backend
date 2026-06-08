from django.contrib import admin
from .models import IncidentType, IncidentReport, IncidentCorroboration, SafetyZone, AreaRiskScore


@admin.register(IncidentType)
class IncidentTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'severity_default', 'icon']
    search_fields = ['name']
    ordering = ['name']


@admin.register(IncidentReport)
class IncidentReportAdmin(admin.ModelAdmin):
    list_display = ['id', 'title', 'incident_type', 'severity', 'verification_status', 'status', 'state', 'created_at']
    list_filter = ['status', 'verification_status', 'incident_type', 'severity', 'state']
    search_fields = ['title', 'description', 'location_description', 'state', 'lga']
    readonly_fields = ['id', 'created_at', 'updated_at']
    date_hierarchy = 'created_at'


@admin.register(IncidentCorroboration)
class IncidentCorroborationAdmin(admin.ModelAdmin):
    list_display = ['id', 'incident', 'corroboration_type', 'user', 'created_at']
    list_filter = ['corroboration_type']
    search_fields = ['comment']
    readonly_fields = ['id', 'created_at']
    date_hierarchy = 'created_at'


@admin.register(SafetyZone)
class SafetyZoneAdmin(admin.ModelAdmin):
    list_display = ['name', 'zone_type', 'latitude', 'longitude', 'is_24_hours', 'verified']
    list_filter = ['zone_type', 'is_24_hours', 'verified']
    search_fields = ['name', 'description']
    readonly_fields = ['id', 'created_at']


@admin.register(AreaRiskScore)
class AreaRiskScoreAdmin(admin.ModelAdmin):
    list_display = ['id', 'grid_cell_lat', 'grid_cell_lng', 'risk_score', 'incident_count_7d', 'incident_count_30d', 'trend', 'state']
    list_filter = ['trend', 'state']
    readonly_fields = ['id', 'last_calculated']
