import os
import django
import sys
from decimal import Decimal

sys.path.append('src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from purchase.models import PurchaseOrder, Vendor
from inventory.models import Product, Uom, StockLocation, StockQuant, ReorderingRule
from purchase.services import run_reordering_check

def test_reordering():
    print("----- Test 1: Setup -----")
    # 1. Setup
    vendor, _ = Vendor.objects.get_or_create(name="Auto Vendor")
    uom, _ = Uom.objects.get_or_create(name="Units")
    product, _ = Product.objects.get_or_create(name="Auto Product", defaults={'list_price': 100, 'uom': uom})
    
    internal_loc = StockLocation.objects.filter(usage='internal').first()
    if not internal_loc:
        print("INTERNAL LOCATION MISSING")
        return

    # Clear Order History for clean test
    PurchaseOrder.objects.filter(lines__product=product).delete()
    
    # Ensure 0 Stock
    StockQuant.objects.filter(product=product, location=internal_loc).update(quantity=0)
    
    # Create Rule
    rule, _ = ReorderingRule.objects.get_or_create(
        product=product,
        location=internal_loc,
        defaults={'min_qty': 10, 'max_qty': 50, 'vendor': vendor}
    )
    rule.min_qty = 10
    rule.max_qty = 50
    rule.vendor = vendor
    rule.active = True
    rule.save()
    
    print(f"Rule Set: {rule}")
    print(f"Current Stock: 0")
    
    print("\n----- Test 2: Run Automation (Expect PO) -----")
    orders = run_reordering_check()
    print(f"Generated: {orders}")
    
    po = PurchaseOrder.objects.filter(name__in=orders, vendor=vendor).first()
    if po:
        print(f"SUCCESS: PO {po.name} Created.")
        line = po.lines.first()
        print(f"Qty Ordered: {line.quantity} (Expected 50)")
        if line.quantity != 50:
             print("FAILURE: Quantity mismatch.")
    else:
        print("FAILURE: No PO Created.")
        return

    print("\n----- Test 3: Idempotency (Run again) -----")
    # Should NOT decrease or double... 
    # Logic: Virtual (0) + Planned (50) = 50. 
    # 50 >= Min (10). No Action.
    orders_2 = run_reordering_check()
    print(f"Generated 2nd Run: {orders_2}")
    
    line = po.lines.first() # Reload
    print(f"Qty after 2nd run: {line.quantity}")
    
    if line.quantity == 50:
        print("SUCCESS: Idempotency Verified (No double ordering).")
    else:
        print("FAILURE: Quantity changed unexpectedly.")
        
    print("\n----- Test 4: Confirm PO (Incoming Stock) -----")
    po.state = 'purchase'
    po.save()
    # Mock Admin Confirm Action Logic
    from purchase.models import GoodsReceipt
    grn, _ = GoodsReceipt.objects.get_or_create(purchase_order=po)
    grn.generate_moves()
    
    print("PO Confirmed & Moves Generated.")
    
    # Run Check Again
    # Virtual = OnHand(0) + Incoming(50) = 50.
    # Should not order.
    orders_3 = run_reordering_check()
    print(f"Generated 3rd Run: {orders_3}")
    
    if not orders_3:
        print("SUCCESS: Automation respects Incoming Stock.")
    else:
         print(f"FAILURE: Generated unexpected orders: {orders_3}")

if __name__ == '__main__':
    test_reordering()
