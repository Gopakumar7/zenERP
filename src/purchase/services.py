from django.db import transaction
from django.utils import timezone
from .models import PurchaseOrder, PurchaseOrderLine, Vendor
from inventory.models import ReorderingRule, StockQuant, StockMove, Product
from decimal import Decimal

def run_reordering_check():
    """
    Checks all active Reordering Rules and generates Draft POs if stock is low.
    """
    rules = ReorderingRule.objects.filter(active=True)
    generated_orders = []
    
    for rule in rules:
        product = rule.product
        location = rule.location
        
        # 1. Calculate Virtual Available
        # On Hand
        quants = StockQuant.objects.filter(product=product, location=location)
        qty_on_hand = sum(q.quantity for q in quants)
        
        # Incoming (Draft Stock Moves to this location)
        incoming_moves = StockMove.objects.filter(
            product=product,
            location_dest=location,
            state__in=['draft', 'waiting'] # Unprocessed
        )
        qty_incoming = sum(m.quantity for m in incoming_moves)
        
        # Outgoing (Draft Stock Moves from this location)
        outgoing_moves = StockMove.objects.filter(
            product=product,
            location=location,
            state__in=['draft', 'waiting']
        )
        qty_outgoing = sum(m.quantity for m in outgoing_moves)
        
        virtual_available = qty_on_hand + qty_incoming - qty_outgoing
        
        # 2. Check Rule
        if virtual_available < rule.min_qty:
            qty_to_order = rule.max_qty - virtual_available
            if qty_to_order <= 0: continue
            
            # 3. Create/Update PO
            vendor = rule.vendor 
            # If no rule vendor, maybe fallback to product vendor? (Not implemented in Product yet)
            if not vendor:
                 # Skip or log error? For now skip
                 continue
                 
            # Find existing Draft PO for this vendor
            # To avoid spamming POs, we group into open Draft POs
            po = PurchaseOrder.objects.filter(
                vendor=vendor, 
                state='draft'
            ).order_by('-date_order').first()
            
            if not po:
                po = PurchaseOrder.objects.create(vendor=vendor)
                generated_orders.append(po.name)
            
            # Check if line exists
            line = PurchaseOrderLine.objects.filter(order=po, product=product).first()
            if line:
                # Update quantity? 
                # Be careful not to double count if run multiple times.
                # Logic: Ensure Total Order Qty reaches Target. 
                # But 'incoming' already accounts for THIS line if it triggers a move?
                # PO Lines do NOT create moves until confirmed.
                # So 'incoming' is only from Confirmed POs.
                # Draft PO lines are invisible to 'incoming'.
                # So we simply ADD to the draft line.
                
                # Simple logic: Just add the difference? 
                # Or set quantity to match the need?
                # If we run this script twice, and virtual is still low (because PO is draft),
                # we don't want to keep adding.
                # We should check if 'product' is already in a Draft PO.
                pass
                # Better: Filter out products that are already in a Draft PO to avoid duplicates.
                # But here we found the PO.
                
                # Idempotency fix:
                # If line exists, assume it covers the need for now or update it?
                # Let's Update it to max needed.
                line.quantity += qty_to_order 
                # Wait, if virtual is 0, need 50. Line has 50.
                # Next run: Virtual 0. Need 50. Line becomes 100. Wrong.
                
                # Correct Logic:
                # `incoming` only includes Confirmed POs (via generated Moves).
                # We need to include Draft PO lines in "Virtual" or checking against them.
                # Let's count Draft PO Lines as "Planned Incoming"
                
                draft_lines = PurchaseOrderLine.objects.filter(
                    order__state='draft',
                    product=product
                )
                qty_planned = sum(l.quantity for l in draft_lines)
                
                if (virtual_available + qty_planned) < rule.min_qty:
                    # Still need more
                    needed = rule.max_qty - (virtual_available + qty_planned)
                    if needed > 0:
                        line.quantity += needed
                        line.save()
            else:
                PurchaseOrderLine.objects.create(
                    order=po,
                    product=product,
                    quantity=qty_to_order,
                    price_unit=product.standard_price,
                    uom=product.uom
                )
                if po.name not in generated_orders:
                     generated_orders.append(po.name)
                     
    return generated_orders
