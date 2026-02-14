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
    
    # 1. Calculate Cost based on requested UoM
    cost = product.standard_price
    uom_id = request.GET.get('uom_id')
    
    if uom_id:
        try:
            from inventory.models import Uom
            selected_uom = Uom.objects.get(pk=uom_id)
            # Logic: Cost * (Target Ratio / Base Ratio)
            base_ratio = product.uom.ratio if product.uom else 1.0
            target_ratio = selected_uom.ratio
            if base_ratio > 0:
                cost = (product.standard_price * (target_ratio / base_ratio))
        except (Uom.DoesNotExist, ValueError):
            pass

    # 2. Get Valid UoMs
    valid_uoms = []
    if product.uom:
        related = product.uom.get_related_uoms()
        valid_uoms = [{'id': u.id, 'name': u.name} for u in related]

    return JsonResponse({
        'cost': round(float(cost), 2),
        'uom_id': product.uom.id if product.uom else None,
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
