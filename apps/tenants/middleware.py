from django.http import Http404, HttpResponseForbidden
from apps.tenants.models import Tenant


def _debug(msg):
    with open("debug.log", "a", encoding="utf-8") as f:
        f.write(msg + "\n")


class TenantMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def _resolve_tenant_from_user(self, user):
        """Try to determine a tenant from an authenticated user."""
        if hasattr(user, 'owned_tenants') and user.owned_tenants.exists():
            return user.owned_tenants.first()
        if hasattr(user, 'employee_profile') and user.employee_profile:
            return user.employee_profile.tenant
        return None

    def __call__(self, request):
        host = request.get_host().split(':')[0]

        # Determine the base domain and subdomain
        base_domains = ['localhost', '127.0.0.1', 'membau.site', 'membau.com']

        subdomain = None
        is_root_domain = False

        if host in base_domains:
            is_root_domain = True
        else:
            for base in base_domains:
                if host.endswith('.' + base):
                    subdomain = host[:-len('.' + base)]
                    break

        if is_root_domain:
            if host in ['localhost', '127.0.0.1']:
                # On localhost use session-based tenant lookup
                tenant_id = request.session.get('tenant_id')
                if tenant_id:
                    try:
                        request.tenant = Tenant.objects.get(id=tenant_id, is_active=True, is_deleted=False)
                    except Tenant.DoesNotExist:
                        request.tenant = None
                else:
                    # Fallback: resolve tenant from authenticated user
                    request.tenant = None
                    if hasattr(request, 'user') and request.user.is_authenticated:
                        tenant = self._resolve_tenant_from_user(request.user)
                        if tenant:
                            request.tenant = tenant
                            request.session['tenant_id'] = str(tenant.id)
                            _debug(f"AUTO-SET tenant_id={tenant.id} for user={request.user.phone_number}")
            else:
                # Root production domain (membau.site) — no tenant context
                request.tenant = None
        elif subdomain:
            if subdomain not in ['www', 'api', 'admin']:
                try:
                    request.tenant = Tenant.objects.get(subdomain=subdomain, is_active=True, is_deleted=False)
                except Tenant.DoesNotExist:
                    raise Http404("Tenant not found")
            else:
                request.tenant = None
        else:
            request.tenant = None

        # Platform admin paths — no tenant needed, handled by @superadmin_required
        if request.path.startswith('/platform-admin'):
            response = self.get_response(request)
            return response

        # Authorize tenant admin access for authenticated users only.
        # Unauthenticated users are handled by @login_required on the view.
        if request.path.startswith('/tenant-admin'):
            tenant_id_in_session = request.session.get('tenant_id', 'NOT_SET')
            tenant_resolved = request.tenant.subdomain if request.tenant else 'None'
            _debug(f"PATH={request.path} | session.tenant_id={tenant_id_in_session} | tenant={tenant_resolved}")

            if not getattr(request, 'tenant', None):
                _debug("=> 404: no tenant resolved")
                raise Http404("Tenant not found")

            if hasattr(request, 'user') and request.user.is_authenticated:
                user = request.user
                has_access = False

                _debug(f"   user={user.phone_number} role={user.role}")

                if hasattr(user, 'owned_tenants') and user.owned_tenants.filter(id=request.tenant.id).exists():
                    has_access = True
                    _debug("   => GRANTED via owned_tenants")
                elif hasattr(user, 'employee_profile') and getattr(user.employee_profile, 'tenant_id', None) == request.tenant.id:
                    has_access = True
                    _debug("   => GRANTED via employee_profile")

                if not has_access:
                    _debug("   => 403 DENIED")
                    return HttpResponseForbidden(
                        "<h1>403 Forbidden</h1><p>Bạn không có quyền quản trị cửa hàng này.</p>"
                    )
            else:
                _debug("   user not authenticated — deferring to @login_required")

        response = self.get_response(request)
        return response

