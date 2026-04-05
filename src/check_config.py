import os
import django
import sys

# Setup Django
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import CompanyConfiguration

config = CompanyConfiguration.get_solo()
print(f"Active Config: {config.company_name}")
print(f"Timezone: {config.time_zone}")
print(f"Active Flag: {config.is_active}")
