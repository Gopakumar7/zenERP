from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.db.models import Sum
from .models import SaleOrder, SaleOrderLine

@receiver(post_save, sender=SaleOrderLine)
@receiver(post_delete, sender=SaleOrderLine)
def update_order_total(sender, instance, **kwargs):
    """
    Recalculate SaleOrder.amount_total whenever a line is saved or deleted.
    """
    order = instance.order
    # Aggregate subtotal of all lines
    total = order.lines.aggregate(Sum('subtotal'))['subtotal__sum'] or 0.00
    order.amount_total = total
    order.save()
