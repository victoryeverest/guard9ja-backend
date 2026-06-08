from django.contrib import admin
from .models import MissingPerson, SightingReport, NegotiationLog, FamilySupportGroup, GroupMembership


@admin.register(MissingPerson)
class MissingPersonAdmin(admin.ModelAdmin):
    list_display = ['full_name', 'status', 'gender', 'age', 'state', 'last_seen_date', 'is_active', 'created_at']
    list_filter = ['status', 'gender', 'is_active', 'state']
    search_fields = ['full_name', 'distinguishing_features', 'circumstances', 'state', 'lga']
    readonly_fields = ['id', 'created_at', 'updated_at']
    date_hierarchy = 'created_at'


@admin.register(SightingReport)
class SightingReportAdmin(admin.ModelAdmin):
    list_display = ['id', 'missing_person', 'confidence', 'sighting_date', 'is_anonymous', 'has_been_verified', 'created_at']
    list_filter = ['confidence', 'is_anonymous', 'has_been_verified']
    search_fields = ['sighting_description', 'location_description']
    readonly_fields = ['id', 'created_at']
    date_hierarchy = 'sighting_date'


@admin.register(NegotiationLog)
class NegotiationLogAdmin(admin.ModelAdmin):
    list_display = ['id', 'missing_person', 'communication_type', 'date_time', 'ransom_amount', 'ransom_currency']
    list_filter = ['communication_type', 'call_direction', 'ransom_currency']
    search_fields = ['summary', 'contact_number', 'caller_cell_tower']
    readonly_fields = ['id', 'created_at']
    date_hierarchy = 'date_time'


@admin.register(FamilySupportGroup)
class FamilySupportGroupAdmin(admin.ModelAdmin):
    list_display = ['name', 'state', 'is_private', 'created_by', 'created_at']
    list_filter = ['is_private', 'state']
    search_fields = ['name', 'description']
    readonly_fields = ['id', 'created_at']
    date_hierarchy = 'created_at'


@admin.register(GroupMembership)
class GroupMembershipAdmin(admin.ModelAdmin):
    list_display = ['id', 'group', 'user', 'role', 'joined_at']
    list_filter = ['role']
    search_fields = ['group__name', 'user__username']
    readonly_fields = ['id', 'joined_at']
