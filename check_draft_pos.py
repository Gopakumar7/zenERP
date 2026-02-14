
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

from purchase.models import PurchaseOrder, GoodsReceipt

print(" Checking POs and GRNs...")
draft_pos = PurchaseOrder.objects.filter(state__in=['draft', 'sent'])
count = draft_pos.count()
print(f"Found {count} POs in Draft/Sent state.")

if count > 0:
    for po in draft_pos:
        # Check if already has GRN
        has_grn = GoodsReceipt.objects.filter(purchase_order=po).exists()
        print(f" - {po.name} (State: {po.state}) - Has GRN: {has_grn}")

print("-" * 20)
print("GoodsReceiptAdmin should show these if Has GRN is False.")
