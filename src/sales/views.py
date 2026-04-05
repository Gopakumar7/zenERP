from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.views.generic import ListView, DetailView, CreateView
from django.http import HttpResponse, JsonResponse
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from django.utils import timezone
from django.db.models import Sum, Q, F
from django.contrib import messages
from django.urls import reverse

from inventory.models import Product, StockMove, StockLocation, StockQuant
from .models import Customer, SaleOrder, SaleOrderLine

# --- API VIEWS (JSON) ---

@login_required
def get_product_details(request, product_id):
    """API to fetch product details. Optionally handles UoM conversion."""
    product = get_object_or_404(Product, pk=product_id)
    
    # Base data
    price = product.list_price
    uom_id = request.GET.get('uom_id') # Get requested UoM from query params
    
    # If a specific UoM is requested, convert the price
    if uom_id:
        try:
            from inventory.models import Uom
            selected_uom = Uom.objects.get(pk=uom_id)
            # Conversion: Price * (Selected Ratio / Base Ratio)
            # Assuming product.uom is the reference "1.0" or at least the basis for list_price
            base_ratio = product.uom.ratio if product.uom else 1.0
            target_ratio = selected_uom.ratio
            
            # Example: Soda (Unit, ratio 1, price 10). Select Carton (ratio 8).
            # New Price = 10 * (8 / 1) = 80.
            if base_ratio > 0:
                 price = (product.list_price * (target_ratio / base_ratio))
        except (Uom.DoesNotExist, ValueError, TypeError):
            pass # Keep default price if error

    # Fetch Stock Available (Reuse logic from get_stock_check)
    from inventory.models import StockQuant
    quants = StockQuant.objects.filter(product=product, location__usage='internal')
    stock_available = quants.aggregate(Sum('quantity'))['quantity__sum'] or 0.0

    data = {
        'price': round(float(price), 2),
        'uom_id': product.uom.id if product.uom else None, # Default UoM for auto-select
        'uom_name': product.uom.name if product.uom else '',
        'valid_uoms': [{'id': u.id, 'name': u.name} for u in product.uom.get_related_uoms()] if product.uom else [],
        'stock_available': float(stock_available)
    }
    return JsonResponse(data)

@login_required
def get_customer_details(request, customer_id):
    customer = get_object_or_404(Customer, pk=customer_id)
    
    # Format Address
    address_parts = [
        customer.address_line1,
        customer.city,
        customer.state,
        customer.country,
        customer.postal_code
    ]
    formatted_address = ", ".join(filter(None, address_parts))
    
    formatted_address = ", ".join(filter(None, address_parts))
    
    # Format Billing Address
    if customer.billing_same_as_shipping:
        billing_address = formatted_address
    else:
        billing_parts = [
            customer.billing_address_line1,
            customer.billing_city,
            customer.billing_state,
            customer.billing_country,
            customer.billing_postal_code
        ]
        billing_address = ", ".join(filter(None, billing_parts))

    return JsonResponse({
        'name': customer.name,
        'phone': customer.phone,
        'address': formatted_address,
        'billing_address': billing_address
    })

@login_required
def get_stock_check(request, product_id):
    """
    Returns total internal stock for the product.
    Logic: Sum of all StockQuant where usage='internal'
    """
    product = get_object_or_404(Product, pk=product_id)
    
    quants = StockQuant.objects.filter(product=product, location__usage='internal')
    total_qty = quants.aggregate(Sum('quantity'))['quantity__sum'] or 0.0
    
    # TODO: Calculate 'Reserved' based on un-done Delivery Orders/Sale Orders if implemented
    from decimal import Decimal
    reserved_qty = Decimal('0.0')

    # Color Logic handled by Frontend, but we can send a hint
    # Thick Green: >= 10 (arbitrary for now, or compare to requested qty if passed)

    return JsonResponse({
        'name': product.name,
        'available': float(total_qty),
        'reserved': float(reserved_qty),
        'net': float(total_qty) - float(reserved_qty),
        'locations': list(quants.values('location__name', 'quantity'))
    })

@login_required
def get_price_history(request, customer_id, product_id):
    """Return last 3 invoice lines for this customer and product"""
    # Switch to InvoiceLine to capture direct invoices and billed orders
    from .models import InvoiceLine
    history = InvoiceLine.objects.filter(
        invoice__customer_id=customer_id,
        product_id=product_id,
        invoice__state__in=['posted', 'paid'] # Only posted/paid invoices
    ).order_by('-invoice__date_invoice')[:3]
    
    data = []
    for line in history:
        date_str = line.invoice.date_invoice.strftime('%Y-%m-%d') if line.invoice.date_invoice else "N/A"
        data.append({
            'date': date_str,
            'qty': float(line.quantity),
            'price': float(line.price_unit)
        })
        
    return JsonResponse({'history': data})


# --- HTML VIEWS ---

@method_decorator(login_required, name='dispatch')
class QuotationListView(ListView):
    model = SaleOrder
    template_name = 'sales/quotation_list.html'
    context_object_name = 'orders'
    ordering = ['-date_order']

    def get_queryset(self):
        # Filter for Quotations (draft) and Sent
        return SaleOrder.objects.filter(state__in=['draft', 'sent']).order_by('-date_order')

@method_decorator(login_required, name='dispatch')
class QuotationCreateView(CreateView):
    model = SaleOrder
    template_name = 'sales/quotation_form.html'
    fields = ['customer'] # 'date_order' is auto_now_add, so exclude it
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['customers'] = Customer.objects.all()
        context['products'] = Product.objects.filter(type='product') # Only storable products
        return context
    
    def post(self, request, *args, **kwargs):
        # Manual handling of Form + Lines
        
        # 1. Determine Customer
        customer_id = request.POST.get('customer')
        
        if not customer_id:
            # Create NEW Customer (Implicit)
            name = request.POST.get('new_name')
            phone = request.POST.get('new_phone')
            address = request.POST.get('new_address')
            email = request.POST.get('new_email', '')
            
            if not all([name, phone, address]):
                messages.error(request, "Name, Phone, and Address are required when creating a new customer.")
                return redirect('quotation_create')
                
            customer = Customer.objects.create(
                name=name,
                phone=phone,
                address_line1=address, # Simplified mapping
                email=email,
                customer_type='individual' # Default
            )
            # Address snapshot for order
            formatted_address = address
        else:
            # Existing Customer
            customer = Customer.objects.get(pk=customer_id)
            
            # Address snapshot logic
            address_parts = [customer.address_line1, customer.city, customer.state, customer.country]
            formatted_address = ", ".join(filter(None, address_parts))

        # 2. Create Header
        order = SaleOrder.objects.create(
            customer=customer,
            customer_name=customer.name, # Legacy
            customer_phone=customer.phone, # Snapshot
            customer_address=formatted_address, # Snapshot
            state='draft'
        )
        
        # Create Lines
        product_ids = request.POST.getlist('product_id[]')
        quantities = request.POST.getlist('quantity[]')
        prices = request.POST.getlist('price[]')
        uom_ids = request.POST.getlist('uom[]')
        
        total = 0
        for i, pid in enumerate(product_ids):
            if pid:
                qty = float(quantities[i])
                price = float(prices[i])
                uom_id = uom_ids[i] if i < len(uom_ids) and uom_ids[i] else None
                
                line = SaleOrderLine.objects.create(
                    order=order,
                    product_id=pid,
                    quantity=qty,
                    uom_id=uom_id,
                    price_unit=price,
                    subtotal=qty*price
                )
                total += (qty * price)
        
        order.amount_total = total
        order.save()
        
        messages.success(request, f"Quotation {order.name} created successfully.")
        return redirect('quotation_detail', pk=order.pk)

@method_decorator(login_required, name='dispatch')
class QuotationDetailView(DetailView):
    model = SaleOrder
    template_name = 'sales/quotation_detail.html'
    context_object_name = 'order'

@login_required
def quotation_action(request, pk, action):
    order = get_object_or_404(SaleOrder, pk=pk)
    
    if action == 'send_email':
        # Simulate Email sending
        # In real world: send_mail(...)
        order.state = 'sent'
        order.sent_date = timezone.now()
        order.sent_by = request.user
        order.save()
        messages.success(request, f"Quotation {order.name} sent to customer.")
        
    elif action == 'confirm':
        if order.state not in ['draft', 'sent']:
            messages.error(request, "Order must be in 'Draft' or 'Sent' state to confirm.")
        else:
            order.state = 'sale'
            order.save()
            messages.success(request, f"Order {order.name} Confirmed!")
            
    elif action == 'cancel':
        order.state = 'cancel'
        order.save()
        messages.warning(request, f"Order {order.name} Cancelled.")
        
    return redirect('quotation_detail', pk=pk)
