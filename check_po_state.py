
import os
import sys

# Ensure 'src' is in path
current_dir = os.getcwd()
src_dir = os.path.join(current_dir, 'src')
if src_dir not in sys.path:
    sys.path.append(src_dir)

import django
from django.conf import settings

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings') # Changed from src.config.settings to config.settings if src is in path

if not settings.configured:
    django.setup()
else:
    try:
        django.setup()
    except:
        pass

from purchase.models import PurchaseOrder, Vendor

print("Searching for vendor 'ppo'...")
vendors = Vendor.objects.filter(name__icontains='ppo')

if not vendors.exists():
    print("No vendor found with name containing 'ppo'")
else:
    for vendor in vendors:
        print(f"Vendor: {vendor.name} (ID: {vendor.id})")
        pos = PurchaseOrder.objects.filter(vendor=vendor).order_by('-id')
        if not pos.exists():
            print("  No POs found.")
        else:
            for po in pos:
                print(f"  PO: {po.name}, State: '{po.state}', Bills: {po.bills.count()}")
