from django.db import transaction
from django.utils import timezone
from .models import SaleOrder
from inventory.models import StockLocation, StockMove, Product, StockQuant

def confirm_sale_order(order_id):
    """
    Confirms a Sale Order and triggers Inventory Reservation.
    """
    order = SaleOrder.objects.get(pk=order_id)
    
    if order.state == 'sale':
        return # Already confirmed
        
    with transaction.atomic():
        # 1. Update State
        order.state = 'sale'
        order.save()
        
        # 2. Trigger Inventory Reservation (Draft Stock Moves)
        # Find Internal Warehouse Location (Source)
        stock_loc = StockLocation.objects.filter(usage='internal').first()
        if not stock_loc:
            # Fallback or Error
            raise ValueError("No Internal Stock Location found for reservation.")
            
        # Find Customer Location (Dest)
        cust_loc = StockLocation.objects.filter(usage='customer').first()
        if not cust_loc:
             cust_loc = StockLocation.objects.create(name="Customers", usage="customer")
             
        for line in order.lines.all():
            if line.product.type == 'product': # Only storable products
                StockMove.objects.create(
                    name=f"{order.name}: {line.product.name}",
                    product=line.product,
                    quantity=line.quantity,
                    uom=line.uom,
                    location=stock_loc,
                    location_dest=cust_loc,
                    state='draft', # Draft = Reserved for this order (conceptually)
                    # origin=order.name # If we add origin field later
                )
    
    return order
