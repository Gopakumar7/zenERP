from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Product, StockLocation, StockQuant
from decimal import Decimal

@receiver(post_save, sender=Product)
def create_default_stock_record(sender, instance, created, **kwargs):
    """
    Automatically creates a zero stock record (StockQuant) in the main warehouse
    when a new storable product is created.
    """
    if created and instance.type == 'product':
        # Find the first internal location (Main Warehouse)
        location = StockLocation.objects.filter(usage='internal').first()
        
        if location:
            StockQuant.objects.get_or_create(
                product=instance,
                location=location,
                defaults={
                    'quantity': Decimal('0.0'),
                    'uom': instance.uom
                }
            )
