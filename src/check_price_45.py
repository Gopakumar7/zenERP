import os
import django
import sys
from decimal import Decimal

# Setup Django
sys.path.append('c:\\Users\\krgop\\Documents\\ERP-Modules\\src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from sales.models import Invoice, InvoiceLine, Customer
from inventory.models import Product
from accounts.models import Tax

def test_price():
    p = Product.objects.filter(name__icontains='Audit Product').first()
    t = Tax.objects.filter(name__icontains='GST 18%').first()
    c = Customer.objects.first()
    
    print(f"Product: {p.name}, Min Cost: {p.minimum_cost}")
    print(f"Tax: {t.name}, Rate: {t.amount}%")
    
    inv = Invoice.objects.create(customer=c)
    line = InvoiceLine(
        invoice=inv,
        product=p,
        quantity=1,
        price_unit=Decimal('45.00'),
        taxes=t
    )
    
    try:
        line.full_clean()
        print("RESULT: VALID (Price 45 is ALLOWED because 45 * 1.18 = 53.10 >= 50.00)")
    except Exception as e:
        print(f"RESULT: INVALID ({e})")

if __name__ == "__main__":
    test_test = test_price()
