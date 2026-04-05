import os
import django
import sys
from django.utils import timezone as tz
from datetime import date, datetime
import datetime as dt_mod
from django.db.models import Q, Sum
import pytz

# Setup Django
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import CompanyConfiguration
from sales.models import Invoice, InvoiceLine, SaleOrder, SaleOrderLine

# ACTIVATE TIMEZONE
config = CompanyConfiguration.get_solo()
tz_name = config.time_zone or 'UTC'
tz.activate(pytz.timezone(tz_name))
print(f"Active Timezone: {tz_name}")

today = tz.localtime().date()
print(f"Today according to tz.localtime(): {today}")

def to_aware(d, end_of_day=False):
    time = dt_mod.time.max if end_of_day else dt_mod.time.min
    return tz.make_aware(dt_mod.datetime.combine(d, time))

print("\n--- Searching for Qty 10 in ALL Invoices ---")
inv_lines_10 = InvoiceLine.objects.filter(quantity=10)
if not inv_lines_10.exists():
    print("No invoice with qty 10 found.")
for line in inv_lines_10:
    local_dt = tz.localtime(line.invoice.date_invoice)
    print(f"Invoice {line.invoice.name}: Qty {line.quantity} | State: {line.invoice.state} | Origin: {repr(line.invoice.origin)} | Date(Local): {local_dt}")

print("\n--- Recent Invoices (Last 5) ---")
for inv in Invoice.objects.all().order_by('-id')[:5]:
    local_dt = tz.localtime(inv.date_invoice)
    print(f"Invoice {inv.name}: Date(UTC)={inv.date_invoice} | Date(Local)={local_dt} | State={inv.state} | Origin={repr(inv.origin)}")
    for line in inv.lines.all():
        print(f"  - {line.product.name}: Qty {line.quantity}")

print("\n--- TOP PRODUCTS (Volume) Simulation ---")
def get_top_products(start, end):
    so_f = {
        'order__state__in': ['sale', 'paid', 'done'],
        'order__date_order__gte': to_aware(start),
        'order__date_order__lte': to_aware(end, True)
    }
    inv_f = {
        'invoice__state__in': ['posted', 'paid'],
        'invoice__date_invoice__gte': to_aware(start),
        'invoice__date_invoice__lte': to_aware(end, True)
    }

    so_lines = SaleOrderLine.objects.filter(**so_f).values('product__name').annotate(total_qty=Sum('quantity'))
    inv_lines = InvoiceLine.objects.filter(**inv_f).filter(Q(invoice__origin__isnull=True) | Q(invoice__origin='')).values('product__name').annotate(total_qty=Sum('quantity'))
    
    res = {}
    for l in so_lines: res[l['product__name']] = l['total_qty']
    for l in inv_lines: res[l['product__name']] = res.get(l['product__name'], 0) + l['total_qty']
    return res

print(f"Volume for {today}:")
print(get_top_products(today, today))
