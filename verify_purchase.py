import os
import django
import sys
from decimal import Decimal

sys.path.append('src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from purchase.models import PurchaseOrder, PurchaseOrderLine, Vendor, GoodsReceipt
from inventory.models import Product, StockMove, Uom

def test_purchase_trigger():
    print("Creating Test Vendor and Product...")
    vendor, _ = Vendor.objects.get_or_create(name="Test Vendor")
    
    # Create or Get Product
    product = Product.objects.first()
    if not product:
        uom, _ = Uom.objects.get_or_create(name="Units")
        product = Product.objects.create(name="Purchase Test Product", list_price=100, uom=uom)

    print("Creating Purchase Order...")
    po = PurchaseOrder.objects.create(vendor=vendor)
    PurchaseOrderLine.objects.create(order=po, product=product, quantity=10, price_unit=50)
    
    print(f"PO {po.name} Created. State: {po.state}")
    
    # 1. Simulate Confirm Action
    print("Confirming PO...")
    po.state = 'purchase'
    po.save()
    
    # Manually trigger the logic that Admin would do
    grn, _ = GoodsReceipt.objects.get_or_create(purchase_order=po)
    grn.generate_moves() # This is what we added
    
    print(f"GRN {grn.name} Created.")
    
    # 2. Check Draft Moves (Incoming)
    moves = StockMove.objects.filter(name=f"GRN {grn.name}")
    print(f"Stock Moves Found: {moves.count()}")
    for m in moves:
         print(f" - {m.name} [{m.state}] Qty: {m.quantity} (Source: {m.location.usage})")
         
    if moves.filter(state='draft').count() == 1:
        print("SUCCESS: Draft Move Created (Incoming Stock Visible).")
    else:
        print("FAILURE: Draft Move missing or incorrect.")
        return

    # 3. Simulate Process Receipt
    print("Processing Receipt...")
    grn.process_receipt()
    
    # 4. Check Done Moves
    moves = StockMove.objects.filter(name=f"GRN {grn.name}")
    for m in moves:
         print(f" - {m.name} [{m.state}]")
         
    if moves.filter(state='done').count() == 1:
        print("SUCCESS: Move Validated.")
    else:
        print("FAILURE: Move not done.")

if __name__ == '__main__':
    test_purchase_trigger()
