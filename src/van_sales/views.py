from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.utils import timezone
from django.db.models import Sum, Q
from datetime import timedelta
from inventory.models import StockLocation, Product, StockMove, StockQuant, Uom
from sales.models import SaleOrderLine, SaleOrder, Invoice, InvoiceLine
from .models import VanSession, VanStockTemplate

from decimal import Decimal, InvalidOperation
import datetime

def log_to_file(msg):
    with open("debug_log.txt", "a") as f:
        f.write(f"{timezone.now()} - {msg}\n")

@login_required
@user_passes_test(lambda u: u.is_staff, login_url='/admin/login/')
def van_loading(request):
    """Interface to load stock into a Van."""
    # GET context - Default values
    vans = StockLocation.objects.filter(name__icontains='Van')
    templates = VanStockTemplate.objects.all()
    products_qs = Product.objects.all()
    uoms = Uom.objects.all()
    log_to_file(f"DEBUG: Found {uoms.count()} UoMs")
    
    # 0. Get defaults from GET parameters (for state persistence after redirect)
    selected_van_id = request.GET.get('van_id')
    selected_direction = request.GET.get('direction', 'load')
    
    # Try convert van_id to int if present
    try:
        if selected_van_id: 
            selected_van_id = int(selected_van_id)
    except (ValueError, TypeError):
        selected_van_id = None

    # Check for POST and validation errors
    if request.method == 'POST':
        van_id = request.POST.get('van_id')
        action = request.POST.get('action') # 'load_template' or 'transfer'
        
        # Update selections from POST to keep state in case of error re-render
        if van_id:
             try: selected_van_id = int(van_id)
             except: pass
        selected_direction = request.POST.get('direction', 'load')
        
        if action == 'transfer':
            # Process Stock Moves
            direction = request.POST.get('direction', 'load') # 'load' or 'unload'
            
            van_location = get_object_or_404(StockLocation, pk=van_id)
            main_warehouse = StockLocation.objects.filter(usage='internal').exclude(pk=van_id).first()
            
            # Swap source/dest based on direction
            if direction == 'unload':
                source_loc = van_location
                dest_loc = main_warehouse
                move_prefix = "Return/Unload"
            else:
                source_loc = main_warehouse
                dest_loc = van_location
                move_prefix = "Load"

            log_to_file(f"ACTION: {direction.upper()} | Van: {van_location.name} (ID {van_id}) | Source: {source_loc.name} -> Dest: {dest_loc.name}")

            # 1. Validation Phase
            underserved_products = set()
            moves_data = [] # Store valid moves data to avoid re-parsing
            
            for key, value in request.POST.items():
                if key.startswith('qty_'):
                    try:
                        if not value or not value.strip():
                            continue
                            
                        product_id = int(key.replace('qty_', ''))
                        qty = Decimal(value)

                        # UoM Handling
                        uom_id_str = request.POST.get(f'uom_{product_id}')
                        uom_obj = None
                        uom_ratio = Decimal('1.0')
                        
                        if uom_id_str:
                            try:
                                uom_obj = Uom.objects.get(pk=int(uom_id_str))
                                uom_ratio = uom_obj.ratio
                            except (Uom.DoesNotExist, ValueError):
                                pass
                        
                        qty_base = qty * uom_ratio
                        
                        if qty > 0:
                            # Check availability
                            quant = StockQuant.objects.filter(product_id=product_id, location=source_loc).first()
                            current_stock = quant.quantity if quant else Decimal('0.0')
                            
                            log_to_file(f"CHECK: Prod {product_id} | Req: {qty} ({uom_obj}) -> Base: {qty_base} | Avail: {current_stock} @ {source_loc.name}")
                            
                            if qty_base > current_stock:
                                log_to_file(f"FAIL: Insufficient Stock")
                                underserved_products.add(product_id)
                            else:
                                moves_data.append({
                                    'product_id': product_id,
                                    'qty': qty,
                                    'uom': uom_obj
                                })
                    except (ValueError, InvalidOperation) as e:
                        log_to_file(f"ERROR Parsing {key}: {value} -> {e}")
                        pass
            
            # 2. Decision Phase
            if underserved_products:
                log_to_file(f"Validation FAILED for: {underserved_products}")
                # Format detailed error messages
                error_msgs = []
                for pid in underserved_products:
                    p_name = Product.objects.get(pk=pid).name
                    # Re-fetch variables for message (valid because pid is in underserved_products)
                    qty_req = Decimal(request.POST.get(f'qty_{pid}'))
                    
                    # Re-fetch UoM for message
                    uom_id_str = request.POST.get(f'uom_{pid}')
                    uom_str = "Units"
                    if uom_id_str:
                        try:
                           uom_str = Uom.objects.get(pk=int(uom_id_str)).name
                        except: pass
                        
                    quant = StockQuant.objects.filter(product_id=pid, location=source_loc).first()
                    qty_avail = quant.quantity if quant else Decimal('0.0')
                    error_msgs.append(f"{p_name} (Req: {qty_req} {uom_str}, Avail: {qty_avail} base units)")
                
                messages.error(request, f"Insufficient stock to {direction}: {', '.join(error_msgs)}")
            else:
                # All good, process moves
                moves_created = 0
                log_to_file(f"PROCESSING {len(moves_data)} moves")
                for move in moves_data:
                    StockMove.objects.create(
                        name=f"{move_prefix} {van_location.name}",
                        product_id=move['product_id'],
                        quantity=move['qty'],
                        uom=move['uom'],
                        location=source_loc,
                        location_dest=dest_loc,
                        state='draft'
                    ).process()
                    moves_created += 1
                
                log_to_file(f"SUCCESS: Processed {moves_created} moves")
                action_verb = "unloaded" if direction == 'unload' else "loaded"
                messages.success(request, f"Successfully {action_verb} {moves_created} items for {van_location.name}")
                
                # Redirect with params to preserve state
                return redirect(f'/van/loading/?van_id={van_id}&direction={direction}')
    
    # Prepare products list (for both GET and POST-error cases)
    # We convert QuerySet to list of objects to attach temporary attributes
    products = []
    underserved_products = locals().get('underserved_products', set())
    
    for p in products_qs:
        # If POST, preserve input
        if request.method == 'POST':
            input_val = request.POST.get(f'qty_{p.id}')
            if input_val:
                p.input_qty = input_val
            
            # Preserve UoM selection
            input_uom = request.POST.get(f'uom_{p.id}')
            if input_uom:
                p.selected_uom_id = int(input_uom)
        
        # Mark error
        if p.id in underserved_products:
            p.has_error = True
            
        products.append(p)

    # Serialize Template Data for JS
    template_data = {}
    for t in templates:
        template_data[str(t.id)] = {}
        for line in t.lines.all():
            template_data[str(t.id)][str(line.product.id)] = {
                'qty': float(line.quantity),
                'uom_id': line.uom.id if line.uom else None
            }
            
    import json
    # Get Main Warehouse ID for JS
    main_warehouse = StockLocation.objects.filter(usage='internal').exclude(name__icontains='Van').first()
    warehouse_id = main_warehouse.id if main_warehouse else None
    
    return render(request, 'van_sales/loading.html', {
        'vans': vans,
        'templates': templates,
        'products': products,
        'uoms': uoms,
        'template_data_json': json.dumps(template_data),
        'selected_van_id': selected_van_id,
        'selected_direction': selected_direction,
        'warehouse_id': warehouse_id,
    })

# Helper for JS API if needed, or we can do it in the view context
# For simple prototype, let's just make a small utility function
def get_recommendations(van_id):
    """
    Calculate recommended loadout based on last 7 days sales.
    Returns dict: {product_id: recommended_qty}
    """
    today = timezone.now()
    seven_days_ago = today - timedelta(days=7)
    
    # Get Sales made from this Van in last 7 days
    # Assuming SaleOrder has a way to link to Van (via session or location)
    # For now, we approximation: Orders by user who is currently assigned to this Van? 
    # Or strict location link if we add 'warehouse_id' to SaleOrder.
    # Let's assume we can filter by `order__name__startswith="VS"` if we prefix van sales, or keep it simple.
    
    # SIMPLE LOGIC V1: Just global avg for now, to be refined when SaleOrder links to VanLocation
    sales = SaleOrderLine.objects.filter(
        order__date_order__gte=seven_days_ago
    ).values('product').annotate(total_qty=Sum('quantity'))
    
    recommendations = {}
    for item in sales:
        avg_daily = item['total_qty'] / 7
        rec = round(avg_daily * 1.2) # 20% Buffer
        if rec < 1: rec = 1
        recommendations[item['product']] = rec
        
    return recommendations

@login_required
def van_login(request):
    """Select a Van (StockLocation) to start the session."""
    if request.method == 'POST':
        van_id = request.POST.get('van_id')
        if van_id:
            # Create or Get 'Open' session
            van = get_object_or_404(StockLocation, pk=van_id)
            session, created = VanSession.objects.get_or_create(
                salesperson=request.user,
                state='open',
                defaults={'van_location': van}
            )
            # Store session ID in Django session
            request.session['van_session_id'] = session.id
            return redirect('van_product_list')
    
    vans = StockLocation.objects.filter(name__icontains='Van')
    return render(request, 'van_sales/login.html', {'vans': vans})

@login_required
def product_list(request):
    """Grid view of products for the salesperson."""
    session_id = request.session.get('van_session_id')
    if not session_id:
        return redirect('van_login')
    
    # Get Current Session and Location
    van_session = get_object_or_404(VanSession, pk=session_id)
    van_location = van_session.van_location
        
    # Filter products available in THIS van (quantity > 0)
    stock_quants = StockQuant.objects.filter(
        location=van_location,
        quantity__gt=0
    ).select_related('product')
    
    # Create stock map for JS: {product_id: available_qty}
    stock_map = {str(q.product.id): float(q.quantity) for q in stock_quants}
    
    # Extract products from Quants
    products = [q.product for q in stock_quants]
    
    import json
    return render(request, 'van_sales/product_list.html', {
        'products': products,
        'stock_quants': stock_quants,
        'van_name': van_location.name,
        'stock_json': json.dumps(stock_map)
    })

@login_required
def cart_view(request):
    """Simple cart management."""
    session_id = request.session.get('van_session_id')
    if not session_id:
         return redirect('van_login')
         
    van_session = get_object_or_404(VanSession, pk=session_id)
    
    # Pass product details for JS lookup
    products = Product.objects.all()
    products_json = { str(p.id): {'name': p.name, 'price': float(p.list_price)} for p in products}
    
    # Pass Stock Limits
    quants = StockQuant.objects.filter(location=van_session.van_location, quantity__gt=0)
    stock_map = {str(q.product.id): float(q.quantity) for q in quants}
    
    import json
    return render(request, 'van_sales/cart.html', {
        'products_json': json.dumps(products_json),
        'stock_json': json.dumps(stock_map)
    })

@login_required
def checkout_view(request):
    """Finalize order - Creates Direct Invoice."""
    if request.method == 'POST':
        import json
        cart_data = json.loads(request.POST.get('cart_data', '{}'))
        session_id = request.session.get('van_session_id')
        
        if not session_id:
             return redirect('van_login')
             
        van_session = get_object_or_404(VanSession, pk=session_id)
        
        # 0. Validation Phase: Check if Van has enough stock
        underserved = []
        for pid, qty in cart_data.items():
            if qty > 0:
                pid = int(pid)
                quant = StockQuant.objects.filter(product_id=pid, location=van_session.van_location).first()
                available = quant.quantity if quant else Decimal('0.0')
                
                # Check decimal against qty (which might be float from JSON)
                requested_qty = Decimal(str(qty))
                
                if requested_qty > available:
                    underserved.append(f"Product ID {pid} (Req: {requested_qty}, Avail: {available})")
        
        if underserved:
            # Reject Sale
            messages.error(request, f"Checkout Failed: Insufficient stock for: {', '.join(underserved)}")
            return redirect('van_cart')

        # 1. Create Invoice (Direct POS Sale)
        invoice = Invoice.objects.create(
            customer_name="Walk-in Customer", # Could be parametrized later
            state='paid', # Auto-paid for POS
            payment_method='cash' # Default for now
        )
        
        # 2. Get Customer Location (Output)
        customer_loc = StockLocation.objects.filter(usage='customer').first()
        if not customer_loc:
             # Fallback if no customer location exists
             customer_loc = StockLocation.objects.create(name="Customers", usage="customer")
        
        moves_count = 0
        total_amount = Decimal('0.0')
        
        for pid, qty in cart_data.items():
            if qty > 0:
                pid = int(pid)
                requested_qty = Decimal(str(qty))
                
                # Create Line
                product = Product.objects.get(pk=pid)
                line_subtotal = product.list_price * requested_qty
                total_amount += line_subtotal
                
                InvoiceLine.objects.create(
                    invoice=invoice,
                    product=product,
                    quantity=requested_qty,
                    price_unit=product.list_price,
                    subtotal=line_subtotal
                )
                
                # 3. Create Stock Move (Van -> Customer)
                # CRITICAL: Source is van_session.van_location
                StockMove.objects.create(
                    name=f"Invoice {invoice.name}",
                    product=product,
                    quantity=requested_qty,
                    location=van_session.van_location, # DEDUCT FROM VAN
                    location_dest=customer_loc,
                    state='draft'
                ).process()
                moves_count += 1
        
        invoice.amount_total = total_amount
        invoice.save()
        
        messages.success(request, f"Invoice {invoice.name} Created! {moves_count} items sold.")
        return render(request, 'van_sales/checkout_success.html', {'invoice': invoice}) # Pass invoice to success template

    return redirect('van_cart')

@login_required
def van_close_session(request):
    """Close the Van Session."""
    session_id = request.session.get('van_session_id')
    if not session_id:
        return redirect('van_login')
        
    session = get_object_or_404(VanSession, pk=session_id)
    
    if request.method == 'POST':
        # Process Closing
        actual_cash = float(request.POST.get('actual_cash', 0))
        # Update Session
        session.state = 'closed'
        session.end_date = timezone.now()
        session.save()
        
        # Clear session
        del request.session['van_session_id']
        
        messages.success(request, f"Session closed. Cash collected: {actual_cash}")
        return redirect('van_login')

    return render(request, 'van_sales/close_session.html', {'session': session})

@login_required
def api_get_location_stock(request, location_id):
    """API to get current stock for a location."""
    import json
    from django.http import JsonResponse
    
    location = get_object_or_404(StockLocation, pk=location_id)
    quants = StockQuant.objects.filter(location=location, quantity__gt=0)
    
    data = {}
    for q in quants:
        data[q.product.id] = float(q.quantity)
        
    return JsonResponse(data)
