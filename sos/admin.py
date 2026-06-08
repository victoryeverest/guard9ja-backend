from django.contrib import admin
from .models import SOSAlert, SOSLocationUpdate, CheckIn, SOSNotificationLog


@admin.register(SOSAlert)
class SOSAlertAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'status', 'trigger_method', 'triggered_at', 'acknowledged_at', 'resolved_at']
    list_filter = ['status', 'trigger_method']
    search_fields = ['user__username', 'location_description', 'route_name']
    readonly_fields = ['id', 'triggered_at']
    date_hierarchy = 'triggered_at'


@admin.register(SOSLocationUpdate)
class SOSLocationUpdateAdmin(admin.ModelAdmin):
    list_display = ['id', 'alert', 'latitude', 'longitude', 'timestamp']
    list_filter = ['timestamp']
    readonly_fields = ['id', 'timestamp']
    date_hierarchy = 'timestamp'


@admin.register(CheckIn)
class CheckInAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'destination', 'status', 'next_check_in_at', 'created_at']
    list_filter = ['status']
    search_fields = ['user__username', 'destination', 'route_name']
    readonly_fields = ['id', 'created_at']
    date_hierarchy = 'created_at'


@admin.register(SOSNotificationLog)
class SOSNotificationLogAdmin(admin.ModelAdmin):
    list_display = ['id', 'alert', 'channel', 'recipient', 'status', 'sent_at']
    list_filter = ['channel', 'status']
    search_fields = ['recipient']
    readonly_fields = ['id', 'sent_at']
    date_hierarchy = 'sent_at'
