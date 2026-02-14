
from django.db.models import Sum
from inventory.models import Product, StockQuant
from purchase.models import PurchaseOrder
from sales.models import SaleOrder
# from accounts.models import JournalItem # For vendor balance if needed

def get_product_stock(product_name):
    """
    Finds a product by name (fuzzy match ideally, but starts_with for now) 
    and returns its total internal stock.
    """
    products = Product.objects.filter(name__icontains=product_name)
    if not products.exists():
        return f"I couldn't find any product matching '{product_name}'."
    
    # If multiple, list them? Or just pick first?
    # Let's pick the first one for simplicity or summarize.
    if products.count() > 3:
        return f"I found multiple products matching '{product_name}'. Can you be more specific?"
        
    response = []
    for product in products:
        # Calculate Stock
        quants = StockQuant.objects.filter(product=product, location__usage='internal')
        total_qty = quants.aggregate(Sum('quantity'))['quantity__sum'] or 0
        response.append(f"{product.name}: {total_qty} {product.uom.name if product.uom else 'Units'}")
        
    return "\n".join(response)

def get_po_status(po_name):
    """
    Finds a PO by name/reference and returns its status.
    """
    # Try exact match first, then potential match
    po = PurchaseOrder.objects.filter(name__icontains=po_name).first()
    if not po:
        return f"I couldn't find a Purchase Order number matching '{po_name}'."
        
    state_display = dict(PurchaseOrder.STATE_CHOICES).get(po.state, po.state)
    return f"Purchase Order {po.name} is currently in **{state_display}** state. Total Amount: {po.amount_total}"

def get_so_status(so_name):
    """
    Finds a SO by name/reference.
    """
    so = SaleOrder.objects.filter(name__icontains=so_name).first()
    if not so:
         # Try to find by customer ref?
         return f"I couldn't find a Sales Order matching '{so_name}'."
    
    state_display = dict(SaleOrder.STATE_CHOICES).get(so.state, so.state)
    return f"Sales Order {so.name} is **{state_display}**. Total: {so.amount_total}"

# Registry of actions available to the NLP engine
ACTIONS = {
    'check_stock': get_product_stock,
    'check_po': get_po_status,
    'check_so': get_so_status
}

import re
def extract_entity(query, intent):
    """
    Very basic entity extraction based on intent.
    Ideally this would be another NLP step (NER).
    For now, regex heuristics or simple split.
    """
    query = query.lower()
    
    if intent == 'check_stock':
        # Remove common prefixes
        patterns = [
            r"stock (?:level|of) (.+)",
            r"how many (.+) do we have",
            r"inventory (?:for|of) (.+)",
            r"check (.+) stock",
             # Fallback: assume the whole query minus the command word is the entity if short?
        ]
        for p in patterns:
            match = re.search(p, query)
            if match:
                return match.group(1).strip("?. ") # Strip space too
        
        # Fallback: if query contains "stock"
        if "stock" in query:
             parts = query.split("stock")
             if len(parts) > 1 and parts[1].strip():
                 return parts[1].strip("?. ")
        
        # If no pattern matches, maybe the user just typed the product name?
        # Unlikely. Let's return the last few words?
        return query.replace("check", "").replace("stock", "").strip("?. ")

    elif intent in ['check_po', 'check_so']:
        # Look for patterns like PO-XXXX or numbers
        # Expanded pattern to catch PO-TEST-001 (words)
        match = re.search(r"((?:po|so|rfp|bill|inv|preq)[-/\s]?[a-zA-Z0-9]+[-/\d]*)", query.lower())
        if match:
            return match.group(1).upper() # Normalize to Upper
            
        # Or look for just huge numbers?
        # Or just return everything after "status of"
        if "status of" in query:
             return query.split("status of")[1].strip("?. ").upper()
             
    return query.strip() # Return raw query as entity if all else fails
