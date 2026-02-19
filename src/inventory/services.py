from django.db import transaction
from decimal import Decimal
from .models import StockQuant

def process_stock_move(move):
    """
    Process a StockMove: Update Quants for Source and Dest locations.
    """
    if move.state != 'draft':
        return

    # Convert to Base Units
    ratio = move.uom.ratio if move.uom else Decimal('1.0')
    qty_base = move.quantity * ratio
    
    with transaction.atomic():
        # Update Source (decrease)
        if move.location.usage == 'internal':
            quant, _ = StockQuant.objects.get_or_create(product=move.product, location=move.location)
            
            # Validation: Warn but Allow Negative Stock (as per user request)
            # if quant.quantity < qty_base:
            #     raise ValueError(f"Insufficient Stock for {move.product.name} at {move.location.name}. Required: {qty_base}, Available: {quant.quantity}")
            
            quant.quantity -= qty_base
            quant.save()
            
        # Update Dest (increase)
        if move.location_dest.usage == 'internal':
            quant_dest, _ = StockQuant.objects.get_or_create(product=move.product, location=move.location_dest)
            quant_dest.quantity += qty_base
            quant_dest.save()
            
        move.state = 'done'
        move.save()

    # --- Accounting for Outgoing Shipments (Delivery) ---
    # Internal -> Customer = Credit Stock (Asset), Debit COGS (Expense)
    if move.location.usage == 'internal' and move.location_dest.usage == 'customer':
        # Check accounts
        prod = move.product
        acc_stock = getattr(prod, 'property_account_stock', None)
        acc_expense = getattr(prod, 'property_account_expense', None)
        
        if acc_stock and acc_expense and prod.standard_price > 0:
            from accounts.models import Journal, JournalEntry, JournalItem
            from django.utils import timezone
            
            # Find Stock Journal
            journal = Journal.objects.filter(code='STK').first()
            if not journal:
                 journal = Journal.objects.filter(type='general').first()
                 
            if journal:
                amount = Decimal(qty_base) * prod.standard_price
                
                je = JournalEntry.objects.create(
                    journal=journal,
                    date=timezone.now().date(),
                    ref=f"Unloading: {move.name}",
                    name=f"DRAFT/STK/{move.pk}", # Ensure unique name to avoid conflict
                    state='posted'
                )
                
                # Debit COGS (Expense)
                JournalItem.objects.create(
                    entry=je,
                    account=acc_expense,
                    label=f"COGS: {prod.name}",
                    debit=amount,
                    credit=0
                )
                
                # Credit Stock (Asset)
                JournalItem.objects.create(
                    entry=je,
                    account=acc_stock,
                    label=f"Stock Out: {prod.name}",
                    debit=0,
                    credit=amount
                )
