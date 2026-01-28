from django.utils import timezone
import pytz
from .models import CompanyConfiguration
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
