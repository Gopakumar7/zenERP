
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

print("Checking PO States:")
all_pos = PurchaseOrder.objects.all()
for po in all_pos:
    has_grn = po.receipts.exists()
    print(f" - {po.name}: State='{po.state}', HasGRN={has_grn}")

print("\nSimulating Admin Filter (['purchase', 'done']):")
processed_ids = GoodsReceipt.objects.values_list('purchase_order_id', flat=True)
qs = PurchaseOrder.objects.filter(state__in=['purchase', 'done']).exclude(id__in=processed_ids)
print(f"QuerySet Count: {qs.count()}")
for po in qs:
    print(f" -> Available: {po.name}")
