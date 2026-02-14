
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
if not vendor:
    print("No vendor found. Creating one.")
    vendor = Vendor.objects.create(name="Test Vendor")

# Create a Draft PO
po = PurchaseOrder.objects.create(
    vendor=vendor,
    state='draft'
)
print(f"Created Draft PO: {po.name} (ID: {po.id}) for vendor {vendor.name}")
