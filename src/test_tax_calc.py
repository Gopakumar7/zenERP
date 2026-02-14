import os
import django
import sys
from decimal import Decimal

sys.path.append('c:\\Users\\krgop\\Documents\\ERP-Modules\\src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from sales.models import Invoice, InvoiceLine, Customer
from accounts.models import Tax, Account
from inventory.models import Product, Uom

def test_tax_calculation():
    print("=== Testing Tax Calculation ===")
    
    # Setup
    cust = Customer.objects.first()
    uom = Uom.objects.first()
    prod = Product.objects.first()
    
    # 1. Exclusive Tax (Standard)
    # Price 100, Tax 5% -> Tax = 5, Total = 105
    tax_excl = Tax.objects.create(name="Test Excl 5%", amount=5.0, amount_type='percent', price_include=False)
    
    inv1 = Invoice.objects.create(customer=cust)
    line1 = InvoiceLine.objects.create(invoice=inv1, product=prod, quantity=1, price_unit=100)
    line1.taxes.add(tax_excl)
    inv1.save() # Triggers compute
    
    line1.refresh_from_db()
    print(f"\n[Test 1] Exclusive Tax (100 + 5%)")
    print(f"Subtotal: {line1.price_subtotal} (Expected: 100.00)")
    print(f"Tax:      {line1.price_tax} (Expected: 5.00)")
    print(f"Total:    {line1.price_total} (Expected: 105.00)")
    
    if line1.price_total == Decimal('105.00'):
        print("PASS")
    else:
        print("FAIL")

    # 2. Inclusive Tax (Reverse)
    # Price 105, Tax 5% Included -> Base = 100, Tax = 5
    # Formula: Tax = Price - (Price / (1 + Rate))
    tax_incl = Tax.objects.create(name="Test Incl 5%", amount=5.0, amount_type='percent', price_include=True)
    
    inv2 = Invoice.objects.create(customer=cust)
    line2 = InvoiceLine.objects.create(invoice=inv2, product=prod, quantity=1, price_unit=105)
    line2.taxes.add(tax_incl)
    inv2.save()
    
    line2.refresh_from_db()
    print(f"\n[Test 2] Inclusive Tax (105 incl 5%)")
    # Base should be 100
    print(f"Subtotal: {line2.price_subtotal} (Expected: 100.00)")
    print(f"Tax:      {line2.price_tax} (Expected: 5.00)")
    print(f"Total:    {line2.price_total} (Expected: 105.00)")
    
    if line2.price_subtotal == Decimal('100.00') and line2.price_tax == Decimal('5.00'):
        print("PASS")
    else:
        print("FAIL - Likely treated as Exclusive (Base 105 + 5% = 110.25)")

    # Cleanup
    tax_excl.delete()
    tax_incl.delete()
    inv1.delete()
    inv2.delete()

if __name__ == "__main__":
    test_tax_calculation()
