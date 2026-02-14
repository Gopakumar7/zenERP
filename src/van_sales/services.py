from django.db import transaction
from django.shortcuts import get_object_or_404
from decimal import Decimal
from inventory.models import StockQuant, Product, StockLocation, StockMove
from sales.models import Invoice, InvoiceLine
from .models import VanSession
from django.utils import timezone

def process_van_checkout(session_id, cart_data):
    """
    Process Van Sales Checkout: Validate Stock, Create SO, Invoice, Post, Move Stock.
    Returns: The Created Invoice object.
    Raises: ValueError if stock insufficient or session invalid.
    """
    if not session_id:
        raise ValueError("Invalid Session")
            
    van_session = get_object_or_404(VanSession, pk=session_id)
    
    with transaction.atomic():
        # 0. Validation Phase
        underserved = []
        for pid, qty in cart_data.items():
            if qty > 0:
                pid = int(pid)
                quant = StockQuant.objects.filter(product_id=pid, location=van_session.van_location).first()
                available = quant.quantity if quant else Decimal('0.0')
                requested_qty = Decimal(str(qty))
                
                if requested_qty > available:
                    underserved.append(f"Product ID {pid} (Req: {requested_qty}, Avail: {available})")
        
        if underserved:
            raise ValueError(f"Insufficient stock for: {', '.join(underserved)}")

        # 1. Create Sale Order
        from core.models import Sequence
        from sales.models import SaleOrder, SaleOrderLine
        
        so_name = Sequence.next_code('sale.order')
        sale_order = SaleOrder.objects.create(
            name=so_name,
            customer_name="Walk-in Customer",
            date_order=timezone.now(),
            state='sale',
            sent_by=van_session.salesperson
        )
        
        # 2. Create Invoice
        invoice = Invoice.objects.create(
            customer_name="Walk-in Customer",
            state='paid',
            payment_method='cash',
            # origin=sale_order.name # If field exists
        )
        
        customer_loc = StockLocation.objects.filter(usage='customer').first()
        if not customer_loc:
            customer_loc = StockLocation.objects.create(name="Customers", usage="customer")
        
        total_amount = Decimal('0.0')
        
        for pid, qty in cart_data.items():
            if qty > 0:
                pid = int(pid)
                requested_qty = Decimal(str(qty))
                product = Product.objects.get(pk=pid)
                
                line_subtotal = product.list_price * requested_qty
                total_amount += line_subtotal
                
                # SO Line
                SaleOrderLine.objects.create(
                    order=sale_order,
                    product=product,
                    quantity=requested_qty,
                    price_unit=product.list_price,
                    subtotal=line_subtotal,
                    uom=product.uom
                )
                
                # Invoice Line
                InvoiceLine.objects.create(
                    invoice=invoice,
                    product=product,
                    quantity=requested_qty,
                    price_unit=product.list_price,
                    price_subtotal=line_subtotal
                )
                
                # 3. Stock Move (Direct deduction)
                # Ideally SO confirmation does this, but for Van Sales we do it explicitly/instantaneously
                StockMove.objects.create(
                    name=f"Delivery {sale_order.name}",
                    product=product,
                    quantity=requested_qty,
                    uom=product.uom,
                    location=van_session.van_location,
                    location_dest=customer_loc,
                    state='draft'
                ).process()

        # Update Totals using the new logic (auto-save hooks might handle this, but let's be safe)
        sale_order.amount_total = total_amount
        sale_order.save()
        
        invoice.amount_total = total_amount
        invoice.save()
        
        # 4. Post Invoice
        invoice.action_invoice_post()
        
        return invoice
