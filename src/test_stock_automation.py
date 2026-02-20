import os
import django
import sys
from decimal import Decimal

# Setup Django Environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from inventory.models import Product, StockLocation, StockQuant, Uom

def test_automation():
    print("=== Testing Stock Record Automation ===")
    
    # 1. Ensure a UOM exists
    uom, _ = Uom.objects.get_or_create(name="Units")
    
    # 2. Create a new storable product
    product_name = "Automation Test Product"
    # Clean up old test data if it exists
    Product.objects.filter(name=product_name).delete()
    
    print(f"Creating product: {product_name}")
    product = Product.objects.create(
        name=product_name,
        type='product',
        list_price=Decimal('10.00'),
        standard_price=Decimal('5.00'),
        uom=uom
    )
    
    # 3. Check if StockQuant was created automatically
    location = StockLocation.objects.filter(usage='internal').first()
    quant = StockQuant.objects.filter(product=product, location=location).first()
    
    if quant:
        print(f"SUCCESS: Zero stock record found for {product.name} at {location.name}")
        print(f"Quantity: {quant.quantity}, UOM: {quant.uom}")
    else:
        print(f"FAILURE: No stock record found for {product.name}")
        
    # Cleanup
    product.delete()
    print("=== Automation Test Complete ===")

if __name__ == "__main__":
    test_automation()
