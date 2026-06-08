from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class UserAdmin(UserAdmin):
    list_display = ['username', 'email', 'phone_number', 'role', 'state', 'is_verified', 'created_at']
    list_filter = ['role', 'is_verified', 'state']
    search_fields = ['username', 'email', 'phone_number', 'first_name', 'last_name']
    fieldsets = UserAdmin.fieldsets + (
        ('Guard9ja Info', {
            'fields': ('phone_number', 'role', 'state', 'lga', 'community_name',
                       'profile_image', 'is_verified', 'emergency_contacts',
                       'latitude', 'longitude', 'device_token', 'is_discreet_mode'),
        }),
    )
