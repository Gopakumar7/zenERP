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
        
        # 2. Trigger Inventory Verification (Optional logging or notification)
        # Note: SaleOrder.save() now handles the automatic creation and processing
        # of StockMoves for confirmed orders in models.py (v10.14).
        pass
    
    return order
