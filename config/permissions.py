"""
Guard9ja Custom Permissions
Granular access control for each module
"""
from rest_framework import permissions


class IsOwnerOrReadOnly(permissions.BasePermission):
    """Only allow the owner of an object to modify it."""
    
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        # Check if the object has a user field matching the request user
        return getattr(obj, 'user', None) == request.user or \
               getattr(obj, 'reported_by', None) == request.user or \
               getattr(obj, 'logged_by', None) == request.user or \
               getattr(obj, 'sent_by', None) == request.user or \
               getattr(obj, 'created_by', None) == request.user or \
               getattr(obj, 'organizer', None) == request.user or \
               getattr(obj, 'uploaded_by', None) == request.user


class IsCommunityMember(permissions.BasePermission):
    """Only allow members of a community to access the resource."""
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        community_id = request.data.get('community') or request.query_params.get('community_id')
        if not community_id:
            return True  # Let the view handle it
        from community.models import CommunityMembership
        return CommunityMembership.objects.filter(
            community_id=community_id, user=request.user, status='active'
        ).exists()


class IsCommunityAdmin(permissions.BasePermission):
    """Only allow admins of a community to perform the action."""
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        community_id = request.data.get('community') or request.query_params.get('community_id')
        if not community_id:
            return True
        from community.models import CommunityMembership
        return CommunityMembership.objects.filter(
            community_id=community_id, user=request.user, role='admin', status='active'
        ).exists()


class IsVerifiedOrReadOnly(permissions.BasePermission):
    """Only allow verified users to create resources."""
    
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        if not request.user.is_authenticated:
            return False
        return request.user.is_verified or request.user.role in ['admin', 'security_agent']


class IsSecurityAgentOrAdmin(permissions.BasePermission):
    """Only allow security agents or admins."""
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        return request.user.role in ['security_agent', 'admin']


class IsSOSOwnerOrResponder(permissions.BasePermission):
    """Allow SOS alert owner or designated responder to modify the alert."""
    
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        # Owner can do anything with their own alert
        if obj.user == request.user:
            return True
        # Security agents / admins can respond/resolve
        if request.user.role in ['security_agent', 'admin']:
            return True
        return False


class CanSendAlert(permissions.BasePermission):
    """Check if user can send alerts in a community."""
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        community_id = request.data.get('community')
        if not community_id:
            return False
        from community.models import CommunityMembership
        return CommunityMembership.objects.filter(
            community_id=community_id, user=request.user, status='active',
            can_receive_alerts=True,
        ).exists()


class CanCreateAdvisory(permissions.BasePermission):
    """Only verified users or security agents can create travel advisories."""
    
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        if not request.user.is_authenticated:
            return False
        return request.user.is_verified or request.user.role in ['security_agent', 'admin']


class CanCreateSafetyZone(permissions.BasePermission):
    """Only verified users or security agents can create safety zones."""
    
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        if not request.user.is_authenticated:
            return False
        return request.user.is_verified or request.user.role in ['security_agent', 'admin']


class IsNegotiationOwner(permissions.BasePermission):
    """Only the person who logged a negotiation can view/edit it."""
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        # View-level: always allow, object-level will filter
        return True
    
    def has_object_permission(self, request, view, obj):
        return obj.logged_by == request.user or request.user.role in ['admin', 'security_agent']
