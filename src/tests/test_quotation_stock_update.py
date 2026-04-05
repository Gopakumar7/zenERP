import os
import django
import sys
from decimal import Decimal

# Setup Django
sys.path.append(os.path.join(os.getcwd(), 'src'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from sales.models import SaleOrder, SaleOrderLine, Customer
from inventory.models import Product, StockLocation, StockQuant, Uom, StockMove
from accounts.models import Account, Journal, Tax, JournalEntry
from django.utils import timezone

def test_quotation_confirmation_from_sent():
    print("--- Testing Quotation Confirmation from 'sent' state ---")
    
    # 1. Setup Data - Use unique names to avoid conflicts with existing data
    test_run_id = timezone.now().strftime("%H%M%S")
    customer, _ = Customer.objects.get_or_create(name=f"Test Customer {test_run_id}")
    uom, _ = Uom.objects.get_or_create(name="Unit", defaults={'ratio': 1.0})
    product, _ = Product.objects.get_or_create(
        name=f"Test Product {test_run_id}",
        defaults={'type': 'product', 'uom': uom, 'standard_price': Decimal('10.0')}
    )
    
    # Check if we have locations. If multiple internal, SaleOrder selects .first()
    # To be sure we test the right thing, we check what 'first()' would be.
    existing_stock_loc = StockLocation.objects.filter(usage='internal').first()
    if existing_stock_loc:
        stock_loc = existing_stock_loc
        print(f"Using existing internal location: {stock_loc.name}")
    else:
        stock_loc = StockLocation.objects.create(name=f"Warehouse {test_run_id}", usage="internal")
        print(f"Created new internal location: {stock_loc.name}")
        
    cust_loc, _ = StockLocation.objects.get_or_create(name="Customers", defaults={'usage': 'customer'})
    
    # Set initial stock for THIS product at THIS location
    quant, _ = StockQuant.objects.get_or_create(product=product, location=stock_loc)
    initial_qty = 100
    quant.quantity = initial_qty
    quant.save()
    
    print(f"Initial Stock at {stock_loc.name}: {initial_qty}")

    # 2. Create Quotation in 'draft'
    order = SaleOrder.objects.create(
        customer=customer,
        state='draft',
        payment_method='cash'
    )
    # Give it a unique product
    line = SaleOrderLine.objects.create(
        order=order,
        product=product,
        quantity=5,
        price_unit=Decimal('20.0'),
        uom=uom
    )
    
    # Ensure name is generated
    order.refresh_from_db()
    print(f"Created Quotation: {order.name}, State: {order.state}")

    # 3. Transition to 'sent'
    order.state = 'sent'
    order.save()
    print(f"Updated State to: {order.state}")

    # Verify no stock moves yet
    moves_count = StockMove.objects.filter(name__startswith=f"{order.name}:").count()
    print(f"Stock Moves before confirmation: {moves_count}")
    assert moves_count == 0, "Stock moves should not exist yet"

    # 4. Confirm Quotation (Transition 'sent' -> 'sale')
    print("Confirming Quotation...")
    order.state = 'sale'
    order.save()
    
    # 5. Verify Results
    order.refresh_from_db()
    print(f"Current State: {order.state}")
    
    # Check Stock Moves
    moves = StockMove.objects.filter(name__startswith=f"{order.name}:")
    print(f"Stock Moves after confirmation: {moves.count()}")
    for m in moves:
        print(f" - Move: {m.name}, Qty: {m.quantity}, State: {m.state}")
        print(f"   From: {m.location.name} ({m.location.usage}), To: {m.location_dest.name} ({m.location_dest.usage})")
    
    assert moves.count() > 0, "Stock moves should be created"
    
    # Check Quant for the move's source location
    move = moves.first()
    q = StockQuant.objects.get(product=product, location=move.location)
    print(f"Final Stock at {move.location.name}: {q.quantity}")
    
    # IMPORTANT: We need to check if the move actually used the same location as we seeded.
    # SaleOrder.save() uses .first() which might not be our 'stock_loc' if there are multiple.
    if move.location == stock_loc:
        assert q.quantity == initial_qty - 5, f"Stock at {move.location.name} should be {initial_qty - 5}, but is {q.quantity}"
    else:
        print(f"Warning: Move used different internal location {move.location.name} instead of {stock_loc.name}")
        # At least verify it was decremented (it starts at 0 if it was a different one)
        # But for this test, we want to see it work.
        # If it was a different location, initial was 0, so it should be -5
        assert q.quantity == -5, f"Stock at {move.location.name} should be -5 (since it was 0), but is {q.quantity}"

    # Check Accounting
    entry = JournalEntry.objects.filter(ref=order.name).first()
    if entry:
        print(f"Journal Entry created: {entry.name}, State: {entry.state}")
    else:
        print("Warning: Journal Entry NOT found.")
    
    print("--- Test Passed Successfully ---")

if __name__ == "__main__":
    try:
        test_quotation_confirmation_from_sent()
    except Exception as e:
        import traceback
        traceback.print_exc()
        sys.exit(1)
