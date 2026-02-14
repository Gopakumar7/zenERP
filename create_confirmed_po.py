
import os
import sys

# Ensure 'src' is in path
current_dir = os.getcwd()
src_dir = os.path.join(current_dir, 'src')
if src_dir not in sys.path:
    sys.path.append(src_dir)

import django
from django.conf import settings

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

if not settings.configured:
    django.setup()
else:
    try:
        django.setup()
    except:
        pass

from purchase.models import PurchaseOrder, Vendor

# Get any vendor
vendor = Vendor.objects.first()

# Create a Confirmed PO
po = PurchaseOrder.objects.create(
    vendor=vendor,
    state='purchase' # Confirmed
)
print(f"Created Confirmed PO: {po.name} (ID: {po.id}) for vendor {vendor.name}")
