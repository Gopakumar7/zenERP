import os
import django
from decimal import Decimal

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from inventory.models import Product, Uom
from purchase.models import PurchaseOrder, PurchaseOrderLine, Vendor
from accounts.models import Tax
from django.test import RequestFactory
from django.contrib.auth import get_user_model
from purchase.views import get_product_cost
User = get_user_model()

def test_api():
    # Cleanup
    Product.objects.filter(name="Test Product API").delete()
    Vendor.objects.filter(name="Test Vendor API").delete()
    Tax.objects.filter(name="Test Tax API").delete()
    if User.objects.filter(username='testuser_api').exists():
        User.objects.filter(username='testuser_api').delete()

    # Setup test data
    vendor = Vendor.objects.create(name="Test Vendor API")
    uom, _ = Uom.objects.get_or_create(name="Unit", defaults={'ratio': Decimal('1.0')})
    tax = Tax.objects.create(name="Test Tax API", amount=Decimal('5.0'), amount_type='percent', type_tax_use='purchase')
    product = Product.objects.create(name="Test Product API", standard_price=Decimal('10.0'), uom=uom)
    
    # Check standard price
    rf = RequestFactory()
    user = User.objects.create_user(username='testuser_api', password='password')
    
    req = rf.get(f'/purchase/api/product_cost/{product.id}/')
    req.user = user
    resp = get_product_cost(req, product.id)
    print("Standard Price Resp:", resp.content)
    
    # Check latest purchase price and tax
    po = PurchaseOrder.objects.create(vendor=vendor)
    line = PurchaseOrderLine.objects.create(order=po, product=product, price_unit=Decimal('15.0'), quantity=1, uom=uom)
    line.taxes.add(tax)
    
    req = rf.get(f'/purchase/api/product_cost/{product.id}/')
    req.user = user
    resp = get_product_cost(req, product.id)
    print("Latest Purchase Price & Tax Resp:", resp.content)
    
    # Check vendor-specific price with latest purchase tax
    from inventory.models import ProductSupplierInfo
    ProductSupplierInfo.objects.create(product=product, vendor=vendor, price=Decimal('20.0'), uom=uom)
    
    req = rf.get(f'/purchase/api/product_cost/{product.id}/?vendor_id={vendor.id}')
    req.user = user
    resp = get_product_cost(req, product.id)
    print("Vendor-Specific Price + Latest Tax Resp:", resp.content)
    
    import json
    data = json.loads(resp.content)
    assert data['cost'] == 20.0
    assert data['tax_id'] == tax.id
    assert data['tax_name'] == tax.name
    print(f"Assert Verification PASSED: Vendor Price=20.0, Tax ID Correct ({data['tax_name']})")
    
    # Clean up
    product.delete()
    vendor.delete()
    tax.delete()
    user.delete()

if __name__ == "__main__":
    try:
        test_api()
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Test failed: {e}")
