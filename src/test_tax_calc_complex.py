import os
import django
import sys
from decimal import Decimal

sys.path.append('c:\\Users\\krgop\\Documents\\ERP-Modules\\src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from sales.models import Invoice, InvoiceLine, Customer
from accounts.models import Tax
from inventory.models import Product, Uom

def test_mixed_taxes():
    print("=== Testing Mixed Tax Calculation ===")
    
    cust = Customer.objects.first()
    prod = Product.objects.first()
    
    # Scene: Price 105. Included GST 5%, Excluded Cess 1% (on Base).
    # Expected:
    # Base = 100.
    # GST = 5.
    # Cess = 1.
    # Total = 106.
    
    tax_incl = Tax.objects.create(name="GST 5% Incl", amount=5.0, amount_type='percent', price_include=True)
    tax_excl = Tax.objects.create(name="Cess 1% Excl", amount=1.0, amount_type='percent', price_include=False)
    
    inv = Invoice.objects.create(customer=cust)
    line = InvoiceLine.objects.create(invoice=inv, product=prod, quantity=1, price_unit=105)
    
    # We add them in arbitrary order. 
    # M2M ordering is by ID usually, so first created first?
    line.taxes.add(tax_incl, tax_excl) 
    
    inv.save()
    line.refresh_from_db()
    
    print(f"\n[Test Mixed 1] Included First (Likely)")
    print(f"Subtotal: {line.price_subtotal} (Expected: 100.00)")
    print(f"Tax:      {line.price_tax} (Expected: 6.00)")
    print(f"Total:    {line.price_total} (Expected: 106.00)")
    
    # What if we force order? We can't easily without sequence field.
    # But let's check result relative to expectation.
    if line.price_subtotal == Decimal('100.00') and line.price_tax == Decimal('6.00'):
        print("PASS")
    else:
        print(f"FAIL: Logic depended on order? Got {line.price_subtotal} / {line.price_tax}")

    # Cleanup
    tax_incl.delete()
    tax_excl.delete()
    inv.delete()

if __name__ == "__main__":
    test_mixed_taxes()
