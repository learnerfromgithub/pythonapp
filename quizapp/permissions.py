

# ===== permissions.py =====
from rest_framework import permissions

class IsCreatorOrReadOnly(permissions.BasePermission):
    """Allow edits only to the creator (or admins); read to others."""
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        try:
            role = request.user.role
        except Exception:
            role = None
        if role in ['ADMIN']:
            return True
        return getattr(obj, 'creator', None) == request.user

# ===== views.py =====
