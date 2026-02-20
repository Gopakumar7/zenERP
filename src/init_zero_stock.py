import os
import django
import sys
from decimal import Decimal

# Setup Django Environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from inventory.models import Product, StockLocation, StockQuant

def init_zero_stock():
    print("=== Initializing Zero Stock Records ===")
    
    # 1. Get main internal location
    location = StockLocation.objects.filter(usage='internal').first()
    if not location:
        print("Error: No internal stock location found. Please seed master data first.")
        return
    
    print(f"Using location: {location.name}")
    
    # 2. Get all storable products
    products = Product.objects.filter(type='product')
    print(f"Found {products.count()} storable products.")
    
    count = 0
    for product in products:
        quant, created = StockQuant.objects.get_or_create(
            product=product,
            location=location,
            defaults={
                'quantity': Decimal('0.0'),
                'uom': product.uom
            }
        )
        if created:
            count += 1
            print(f"Created zero stock for: {product.name}")
        else:
            print(f"Stock record already exists for: {product.name}")
            
    print(f"\nSuccessfully created {count} new zero stock records.")
    print("=== Stock Initialization Complete ===")

if __name__ == "__main__":
    init_zero_stock()
