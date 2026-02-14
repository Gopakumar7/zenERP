import os
import django
import sys
from decimal import Decimal

# Setup Django
sys.path.append('src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from sales.models import SaleOrder, SaleOrderLine
from inventory.models import Product, Uom, StockMove

def test_trigger():
    print("Creating Test Order...")
    product = Product.objects.first()
    if not product:
        print("No products found")
        return

    order = SaleOrder.objects.create(customer_name="Trigger Test")
    SaleOrderLine.objects.create(order=order, product=product, quantity=5, price_unit=100)
    
    print(f"Order {order.name} created. State: {order.state}")
    
    print("Confirming Order (State -> sale)...")
    order.state = 'sale'
    order.save()
    
    # Check Moves
    moves = StockMove.objects.filter(name__startswith=order.name)
    print(f"Stock Moves Found: {moves.count()}")
    for m in moves:
        print(f" - {m.name} [{m.state}] Qty: {m.quantity}")
        
    if moves.count() > 0:
        print("SUCCESS: Trigger worked.")
    else:
        print("FAILURE: No moves created.")

if __name__ == '__main__':
    test_trigger()
