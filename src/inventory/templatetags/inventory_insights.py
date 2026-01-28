from django import template
from django.db.models import Sum, Q
from django.utils import timezone
from datetime import timedelta
from inventory.models import Product, StockQuant
from sales.models import SaleOrderLine
import json

register = template.Library()

@register.simple_tag
def get_revenue_risks(limit=5):
    """
    Identifies products that are:
    1. Fast Moving (High sales quantity in last 30 days)
    2. Low Stock (Current stock < 10 units)
    """
    # 1. Calculate Sales Velocity (Last 30 Days)
    thirty_days_ago = timezone.now() - timedelta(days=30)
    
    # Aggregate sales per product
    product_sales = SaleOrderLine.objects.filter(
        order__date_order__gte=thirty_days_ago,
        order__state__in=['sale', 'done'] # Only confirmed orders
    ).values('product').annotate(
        total_sold=Sum('quantity')
    ).order_by('-total_sold')[:20] # Look at top 20 movers first
    
    risks = []
    
    for item in product_sales:
        product_id = item['product']
        total_sold = item['total_sold'] or 0
        
        # 2. Check Current Stock
        # Sum stock in "Internal" locations only
        current_stock = StockQuant.objects.filter(
            product_id=product_id,
            location__usage='internal'
        ).aggregate(total=Sum('quantity'))['total'] or 0
        
        # Risk Threshold: Less than 10 units OR less than 50% of monthly sales
        # For simplicity, let's say < 10 units is "Low Stock"
        if current_stock < 10:
            try:
                product = Product.objects.get(id=product_id)
                risks.append({
                    'product': product,
                    'sold_30d': round(total_sold, 1),
                    'stock': round(current_stock, 1)
                })
            except Product.DoesNotExist:
                continue
        
        if len(risks) >= limit:
            break
            
    return risks

@register.simple_tag
def get_stock_distribution(limit=5):
    """
    Returns Top N products by stock quantity for chart visualization.
    """
    # Group by Product, Sum Quantity for Internal Locations
    # We want top stock to show what we have "Available"
    
    # Note: SQLite might struggle with complex groups if not careful, 
    # but straightforward Django aggregation works.
    
    top_stock = StockQuant.objects.filter(
        location__usage='internal'
    ).values('product__name').annotate(
        total_qty=Sum('quantity')
    ).order_by('-total_qty')[:limit]
    
    labels = []
    data = []
    
    for item in top_stock:
        labels.append(item['product__name'])
        data.append(float(item['total_qty']))
        
    return {
        'labels': json.dumps(labels),
        'data': json.dumps(data)
    }
