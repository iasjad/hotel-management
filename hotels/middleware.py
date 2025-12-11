import threading
from django.shortcuts import redirect
from django.urls import reverse
from .models import Tenant

_thread_locals = threading.local()


def get_current_tenant():
    """Get the current tenant from thread-local storage"""
    return getattr(_thread_locals, 'tenant', None)


def set_current_tenant(tenant):
    """Set the current tenant in thread-local storage"""
    _thread_locals.tenant = tenant


class TenantMiddleware:
    """
    Middleware to handle multi-tenancy by setting the current tenant
    based on subdomain or session.

    For this assessment, we'll use session-based tenant selection
    to simplify testing without subdomain setup.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        tenant = None

        tenant_id = request.session.get('tenant_id')
        if tenant_id:
            try:
                tenant = Tenant.objects.get(id=tenant_id, is_active=True)
            except Tenant.DoesNotExist:
                request.session.pop('tenant_id', None)

        # Allow access to login, admin, and static files without tenant
        public_paths = ['/login/', '/logout/', '/admin/', '/select-hotel/', '/static/']
        is_public_path = any(request.path.startswith(path) for path in public_paths)

        if not tenant and not is_public_path:
            if request.user.is_authenticated:
                return redirect('select_hotel')
            else:
                return redirect('login')

        set_current_tenant(tenant)
        request.tenant = tenant

        # Load user profile if authenticated
        if request.user.is_authenticated and tenant:
            from .models import UserProfile
            profile = UserProfile.objects.filter(
                tenant=tenant,
                user=request.user,
                is_active=True
            ).first()
            request.user_profile = profile
        else:
            request.user_profile = None

        response = self.get_response(request)

        set_current_tenant(None)

        return response
