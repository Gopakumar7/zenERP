from django.utils import timezone
import pytz
from .models import CompanyConfiguration
from .tenant_context import set_current_tenant, clear_current_tenant
from django.utils.deprecation import MiddlewareMixin

class TimezoneMiddleware(MiddlewareMixin):
    def process_request(self, request):
        try:
            config = CompanyConfiguration.get_solo()
            if config.time_zone:
                timezone.activate(pytz.timezone(config.time_zone))
            else:
                timezone.deactivate()
        except Exception:
            # Fallback if DB not ready or other issue
            timezone.deactivate()

class TenantMiddleware(MiddlewareMixin):
    def process_request(self, request):
        if request.user.is_authenticated and hasattr(request.user, 'tenant'):
            set_current_tenant(request.user.tenant)
        else:
            set_current_tenant(None)

    def process_response(self, request, response):
        clear_current_tenant()
        return response
