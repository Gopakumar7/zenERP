from django.conf import settings
from .models import CompanyConfiguration

def access_global_config(request):
    """
    Context processor to allow templates to access global settings
    like currency symbol and timezone.
    Usage: {{ company_config.currency_symbol }}
    """
    # Simply return the singleton. 
    # Logic in get_solo ensures it exists.
    return {
        'company_config': CompanyConfiguration.get_solo(),
        'active_modules': getattr(settings, 'ACTIVE_MODULES', [])
    }
