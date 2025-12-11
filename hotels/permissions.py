"""
Role-based permission decorators for view access control.
"""
from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required

from .models import UserProfile, UserRole


def role_required(*roles):
    """
    Decorator to check if user has required role in current tenant.

    Usage:
        @role_required(UserRole.ADMIN)
        def admin_view(request):
            ...

        @role_required(UserRole.ADMIN, UserRole.MANAGER)
        def manager_view(request):
            ...
    """
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):
            # Check if tenant is set
            if not hasattr(request, 'tenant') or not request.tenant:
                messages.error(request, 'Please select a hotel first')
                return redirect('select_hotel')

            # Check if user has profile in this tenant
            profile = UserProfile.objects.filter(
                tenant=request.tenant,
                user=request.user,
                is_active=True
            ).first()

            if not profile:
                messages.error(request, 'You do not have access to this hotel')
                return redirect('select_hotel')

            # Check if user has required role
            if profile.role not in roles:
                messages.error(request, 'You do not have permission to access this page')
                return redirect('dashboard')

            # Attach profile to request for easy access
            request.user_profile = profile
            return view_func(request, *args, **kwargs)

        return wrapper
    return decorator


# Convenience decorators for common role combinations

def admin_required(view_func):
    """Decorator for admin-only views"""
    return role_required(UserRole.ADMIN)(view_func)


def manager_or_admin(view_func):
    """Decorator for manager and admin views"""
    return role_required(UserRole.ADMIN, UserRole.MANAGER)(view_func)


def front_desk_or_higher(view_func):
    """Decorator for front desk, manager, and admin views"""
    return role_required(
        UserRole.ADMIN,
        UserRole.MANAGER,
        UserRole.FRONT_DESK
    )(view_func)


def housekeeping_access(view_func):
    """Decorator for housekeeping staff and managers"""
    return role_required(
        UserRole.ADMIN,
        UserRole.MANAGER,
        UserRole.HOUSEKEEPING
    )(view_func)


def any_staff(view_func):
    """Decorator that allows any authenticated staff member"""
    return role_required(
        UserRole.ADMIN,
        UserRole.MANAGER,
        UserRole.FRONT_DESK,
        UserRole.HOUSEKEEPING
    )(view_func)
