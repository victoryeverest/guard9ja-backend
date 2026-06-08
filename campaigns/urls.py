from django.urls import path
from . import views

app_name = 'campaigns'

urlpatterns = [
    path('', views.CampaignListView.as_view(), name='campaign-list'),
    path('featured/', views.FeaturedCampaignsView.as_view(), name='campaign-featured'),
    path('create/', views.CreateCampaignView.as_view(), name='campaign-create'),
    path('my/', views.MyCampaignsView.as_view(), name='my-campaigns'),
    path('<uuid:pk>/', views.CampaignDetailView.as_view(), name='campaign-detail'),
    path('<uuid:pk>/share/', views.ShareCampaignView.as_view(), name='campaign-share'),
]
