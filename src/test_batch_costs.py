import os
import django
import sys
from decimal import Decimal
from datetime import date

# Setup Django Environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from inventory.models import Product, Batch, StockQuant, StockLocation, Uom
from purchase.models import Vendor, PurchaseOrder, PurchaseOrderLine, GoodsReceipt
from sales.views import get_product_details
from django.test import RequestFactory

def test_batch_tracking():
    print("\n=== Testing Batch Tracking and Cost Display ===")
    
    # 1. Setup Master Data
    vendor, _ = Vendor.objects.get_or_create(name="Batch Test Vendor")
    uom, _ = Uom.objects.get_or_create(name="Units")
    product, _ = Product.objects.get_or_create(
        name="Batch Test Product",
        defaults={'type': 'product', 'list_price': Decimal('200.00'), 'standard_price': Decimal('100.00'), 'uom': uom}
    )
    warehouse, _ = StockLocation.objects.get_or_create(name="Main Warehouse", defaults={'usage': 'internal'})
    
    # Clear old data
    Batch.objects.filter(product=product).delete()
    PurchaseOrder.objects.filter(lines__product=product).delete()
    
    print(f"Product: {product.name}, Standard Price: {product.standard_price}")

    # 2. Simulate Purchase (Cost = 150)
    print("\n--- Simulating Purchase 1 (Cost = 150) ---")
    po1 = PurchaseOrder.objects.create(vendor=vendor)
    PurchaseOrderLine.objects.create(order=po1, product=product, quantity=10, uom=uom, price_unit=Decimal('150.00'))
    po1.state = 'purchase'
    po1.save()
    
    gr1 = GoodsReceipt.objects.create(purchase_order=po1)
    gr1.process_receipt() # This should trigger process_receipt and create Batch
    
    # Verify Batch
    batch1 = Batch.objects.filter(product=product).last()
    if not batch1:
        print("[FAIL] Batch not created after Goods Receipt.")
        return
    print(f"[PASS] Batch created: {batch1.name}, Cost: {batch1.purchase_cost}")

    # 3. Verify API Response
    print("\n--- Verifying API Response ---")
    factory = RequestFactory()
    request = factory.get(f'/sales/product_details/{product.id}/')
    
    # v11.0: Mock User for @login_required
    from django.contrib.auth import get_user_model
    User = get_user_model()
    user, _ = User.objects.get_or_create(username='testadmin', defaults={'is_staff': True})
    request.user = user

    response = get_product_details(request, product.id)
    import json
    data = json.loads(response.content)
    
    print(f"API latest_purchase_cost: {data['latest_purchase_cost']} (Expected 150.0)")
    print(f"API available_batches: {data['available_batches']}")
    
    if data['latest_purchase_cost'] != 150.0:
        print("[FAIL] Incorrect latest_purchase_cost in API.")
    else:
        print("[PASS] Correct latest_purchase_cost in API.")
        
    if not any(b['id'] == batch1.id for b in data['available_batches']):
        print("[FAIL] Batch not found in available_batches API.")
    else:
        print("[PASS] Batch found in available_batches API.")

    # 4. Simulate Purchase 2 (Cost = 180)
    print("\n--- Simulating Purchase 2 (Cost = 180) ---")
    po2 = PurchaseOrder.objects.create(vendor=vendor)
    PurchaseOrderLine.objects.create(order=po2, product=product, quantity=5, uom=uom, price_unit=Decimal('180.00'))
    po2.state = 'purchase'
    po2.save()
    
    gr2 = GoodsReceipt.objects.create(purchase_order=po2)
    gr2.process_receipt()
    
    # Verify latest_purchase_cost updated in API
    response = get_product_details(request, product.id)
    data = json.loads(response.content)
    print(f"API latest_purchase_cost: {data['latest_purchase_cost']} (Expected 180.0)")
    
    if data['latest_purchase_cost'] != 180.0:
        print("[FAIL] latest_purchase_cost not updated in API.")
    else:
        print("[PASS] latest_purchase_cost updated correctly.")

    print("\n=== Test Completed ===")

if __name__ == "__main__":
    test_batch_tracking()
