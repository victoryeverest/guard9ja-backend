"""
Account URL routes
"""
from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from . import views

urlpatterns = [
    # JWT Authentication
    path('login/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('refresh/', TokenRefreshView.as_view(), name='token_refresh'),

    # Registration & Profile
    path('register/', views.RegisterView.as_view(), name='register'),
    path('profile/', views.ProfileView.as_view(), name='profile'),

    # Location & Device
    path('update-location/', views.UpdateLocationView.as_view(), name='update_location'),
    path('device-token/', views.UpdateDeviceTokenView.as_view(), name='device_token'),

    # Emergency Contacts
    path('emergency-contacts/', views.EmergencyContactsView.as_view(), name='emergency_contacts'),

    # Settings
    path('change-password/', views.ChangePasswordView.as_view(), name='change_password'),
    path('toggle-discreet/', views.ToggleDiscreetModeView.as_view(), name='toggle_discreet'),
]
