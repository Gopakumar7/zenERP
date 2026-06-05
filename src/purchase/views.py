from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from inventory.models import Product
from .models import PurchaseOrder

@login_required
def get_product_cost(request, product_id):
    """
    API to fetch product cost price.
    Returns:
    - cost: Calculated cost based on UoM
    - uom_id: Default UoM ID
    - valid_uoms: List of valid UoMs for this product
    """
    product = get_object_or_404(Product, pk=product_id)
    
    # 1. Prioritize Price Fetching
    # A. Check for Vendor-Specific Price (ProductSupplierInfo)
    vendor_id = request.GET.get('vendor_id')
    price = None
    tax_id = None
    tax_name = None
    
    print(f"\n>>> LOGIC EXECUTED: get_product_cost API CALLED")
    print(f"DEBUG: product_id={product_id}, vendor_id={vendor_id}")
    
    # 1. Price Source: Vendor Specific
    if vendor_id:
        from inventory.models import ProductSupplierInfo
        supplier_info = ProductSupplierInfo.objects.filter(product=product, vendor_id=vendor_id).first()
        if supplier_info:
            price = supplier_info.price
            print(f"DEBUG: Found Vendor-Specific Price: {price}")

    # 2. Tax & Price Source: Latest Purchase
    from .models import PurchaseOrderLine
    from core.models import CompanyConfiguration
    config = CompanyConfiguration.get_solo()

    last_line = PurchaseOrderLine.objects.filter(product=product).order_by('-id').first()
    if last_line:
        # Multi-Tax Support (v10.34) - Take first available
        tax_obj = last_line.taxes.all().first()
        if tax_obj:
            # Verify the tax scope matches the current tax system scope (or has no scope)
            if not tax_obj.tax_scope or tax_obj.tax_scope == config.tax_name:
                tax_id = tax_obj.id
                tax_name = tax_obj.name
            
        if price is None:
            price = last_line.price_unit
            print(f"DEBUG: Found Latest Purchase Price: {price}")
        print(f"DEBUG: Found Latest Purchase Tax ID: {tax_id} ({tax_name})")
            
    # 3. Fallback: Standard Price & Default Tax
    if price is None:
        price = product.standard_price
        print(f"DEBUG: Fallback to Product Standard Price: {price}")
    
    if tax_id is None:
        from .models import get_default_purchase_tax
        tax_id = get_default_purchase_tax()
        if tax_id:
            from accounts.models import Tax
            t_obj = Tax.objects.filter(pk=tax_id).first()
            if t_obj:
                tax_name = t_obj.name
        print(f"DEBUG: Fallback to Default Purchase Tax: {tax_id} ({tax_name})")
        
    cost = price
    uom_id = request.GET.get('uom_id')
    
    if uom_id:
        try:
            from inventory.models import Uom
            selected_uom = Uom.objects.get(pk=uom_id)
            # Logic: Price * (Target Ratio / Base Ratio)
            base_ratio = product.uom.ratio if product.uom else Decimal('1.0')
            target_ratio = selected_uom.ratio
            if base_ratio > 0:
                cost = (price * (target_ratio / base_ratio))
        except (Uom.DoesNotExist, ValueError):
            pass

    # 2. Get Valid UoMs
    valid_uoms = []
    if product.uom:
        related = product.uom.get_related_uoms()
        valid_uoms = [{'id': u.id, 'name': u.name} for u in related]

    print(f"DEBUG: Final Price Determined: {cost}")
    return JsonResponse({
        'cost': round(float(cost), 2),
        'uom_id': product.uom.id if product.uom else None,
        'tax_id': tax_id,
        'tax_name': tax_name,
        'valid_uoms': valid_uoms
    })

@login_required
def get_po_lines(request, po_id):
    """API to fetch Purchase Order lines."""
    po = get_object_or_404(PurchaseOrder, pk=po_id)
    data = {
        'lines': [
            {
                'product': line.product.name,
                'qty': float(line.quantity),
                'uom': line.uom.name if line.uom else '',
            }
            for line in po.lines.all()
        ]
    }
    return JsonResponse(data)

@login_required
def get_vendor_pos(request, vendor_id):
    """
    API to fetch unbilled Purchase Orders for a Vendor.
    State must be 'purchase' (Confirmed) and not fully billed.
    Simplification: POs not linked to any VendorBill.
    """
    pos = PurchaseOrder.objects.filter(
        vendor_id=vendor_id, 
        state__in=['purchase', 'done'],
        bills__isnull=True
    ).values('id', 'name', 'amount_total')
    
    data = {
        'pos': list(pos)
    }
    return JsonResponse(data)

@login_required
def get_vendor_details(request, vendor_id):
    """API to fetch vendor contact details."""
    from .models import Vendor
    vendor = get_object_or_404(Vendor, pk=vendor_id)
    
    address_parts = [
        vendor.address_line1,
        vendor.city,
        vendor.country
    ]
    formatted_address = ", ".join(filter(None, address_parts))
    
    return JsonResponse({
        'phone': vendor.phone,
        'email': vendor.email,
        'address': formatted_address
    })
