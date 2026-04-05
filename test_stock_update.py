import os
import sys
import django
from decimal import Decimal

# Setup Django environment
sys.path.append('src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from sales.models import SaleOrder, SaleOrderLine
from sales.services import confirm_sale_order
from inventory.models import Product, StockQuant, StockLocation, Uom
from django.contrib.auth import get_user_model
User = get_user_model()

def test_stock_update():
    print("--- Starting Stock Update Test ---")
    
    # 1. Setup Data
    product = Product.objects.get(id=2)
    warehouse_loc = StockLocation.objects.filter(usage='internal').first()
    
    # Check initial stock
    quant, _ = StockQuant.objects.get_or_create(product=product, location=warehouse_loc)
    initial_qty = quant.quantity
    print(f"Initial Stock for '{product.name}': {initial_qty}")

    # 2. Create Sale Order (Quotation)
    user = User.objects.first()
    import time
    order_name = f"TEST-STOCK-{int(time.time())}"
    order = SaleOrder.objects.create(
        name=order_name,
        customer_name="Test Customer",
        state='draft'
    )
    
    # Add line (1 unit)
    unit_uom = Uom.objects.get(name='Unit')
    line = SaleOrderLine.objects.create(
        order=order,
        product=product,
        quantity=1,
        uom=unit_uom,
        price_unit=product.list_price or Decimal('10.0')
    )
    print(f"Created Quotation '{order.name}' with 1 unit of '{product.name}'")

    # 3. Confirm Order
    print("Confirming Order...")
    confirm_sale_order(order.id)
    
    # Refresh from DB
    order.refresh_from_db()
    print(f"Order State: {order.state}")

    # 4. Check Final Stock
    quant.refresh_from_db()
    final_qty = quant.quantity
    print(f"Final Stock for '{product.name}': {final_qty}")
    
    if initial_qty == final_qty:
        print("RESULT: Stock was NOT updated (remained same).")
    else:
        print(f"RESULT: Stock WAS updated! Delta: {final_qty - initial_qty}")

    # 5. Check Stock Moves
    from inventory.models import StockMove
    moves = StockMove.objects.filter(product=product).order_by('-id')[:1]
    if moves.exists():
        move = moves[0]
        print(f"Recent Stock Move: ID {move.id}, Name: '{move.name}', State: {move.state}")
    else:
        print("No Stock Move found!")

if __name__ == "__main__":
    test_stock_update()
