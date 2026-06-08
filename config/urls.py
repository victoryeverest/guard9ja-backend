"""
Guard9ja URL Configuration
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path('admin/', admin.site.urls),

    # API Documentation
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),

    # Auth
    path('api/auth/', include('accounts.urls')),

    # Module 1: Emergency SOS
    path('api/sos/', include('sos.urls')),

    # Module 2: Incident Mapping
    path('api/incidents/', include('incidents.urls')),

    # Module 3: Missing Persons
    path('api/missing/', include('missing.urls')),

    # Module 4: Safe Routes
    path('api/routes/', include('routes.urls')),

    # Module 5: Community Watch
    path('api/community/', include('community.urls')),

    # Module 6: Campaigns
    path('api/campaigns/', include('campaigns.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
