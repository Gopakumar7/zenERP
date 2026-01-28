from django.core.management.base import BaseCommand
from inventory.models import Product, StockQuant, StockLocation
from decimal import Decimal
import random

class Command(BaseCommand):
    help = 'Seed Data for Dashboard Charts (Categories, Prices, Inventory)'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding Dashboard Data...")

        # 1. Update Product Categories & Prices
        products = Product.objects.all()
        categories = ['Electronics', 'Furniture', 'Consumables', 'Raw Material', 'Services']
        
        for p in products:
            if not p.category or p.category == 'All':
                p.category = random.choice(categories)
            
            if p.standard_price <= 0:
                p.standard_price = Decimal(random.randint(10, 500))
                p.list_price = p.standard_price * Decimal('1.5')
            
            p.save()
            self.stdout.write(f"Updated {p.name}: Cat={p.category}, Price={p.standard_price}")

        # 2. Ensure Inventory Stock
        wh_loc = StockLocation.objects.filter(usage='internal').first()
        if not wh_loc:
             wh_loc = StockLocation.objects.create(name='Main Warehouse', usage='internal')

        for p in products:
            if p.type == 'service': continue
            
            # Check/Create Stock
            quant, created = StockQuant.objects.get_or_create(
                product=p, location=wh_loc,
                defaults={'quantity': Decimal(random.randint(5, 100))}
            )
            if not created and quant.quantity == 0:
                quant.quantity = Decimal(random.randint(5, 100))
                quant.save()

        self.stdout.write(self.style.SUCCESS("Dashboard Data Seeded Successfully."))
