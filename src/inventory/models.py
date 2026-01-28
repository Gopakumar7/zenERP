from django.db import models
from decimal import Decimal

class Uom(models.Model):
    name = models.CharField(max_length=50, unique=True)
    # Self-referencing category: Any UoM can be a category for others
    category = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='sub_units')
    ratio = models.DecimalField(max_digits=10, decimal_places=4, default=Decimal('1.0'))
    
    class Meta:
        verbose_name = "Unit of Measure"
        verbose_name_plural = "Units of Measure"

    def get_related_uoms(self):
        """Returns QuerySet of all UoMs in the same category tree."""
        # 1. Find the root
        root = self
        while root.category:
            root = root.category
        
        # 2. Find all descendants of root (including root itself if it matches criteria)
        # This is a bit complex with standard ORM for recursive, but since depth is low:
        # We can just fetch all and filter by root in python or use a recursive query if supported.
        # Simpler approach: If we assume category link is "derived from".
        # Let's assume a simpler category model where all units share a common 'category_id' if we had one.
        # But here 'category' IS a UoM.
        
        # To find everything in the tree:
        # A bit expensive to crawl up and down.
        # Simplification: Just return all UoMs for now OR (better)
        # If the user's requirement "UoMs which are build on it or on its parents or children"
        
        # Optimized for now: Return self + children + parent (if any)
        # Real recursion would be better.
        
        # Let's fetch ALL UoMs and filter in Python for safety/speed if list is small (<100)
        # Or better: Fetch based on root.
        
        # Find root
        current = self
        while current.category:
            current = current.category
        root = current
        
        # Now find all nodes that eventually point to this root
        # This requires a recursive CTE or python loop.
        # Python loop on all UoMs is acceptable for <1000 units.
        all_uoms = Uom.objects.prefetch_related('category').all()
        related = set()
        
        for u in all_uoms:
            # Trace back to root
            curr = u
            while curr.category:
                curr = curr.category
            if curr == root:
                related.add(u.id)
                
        return Uom.objects.filter(id__in=related)

    def __str__(self):
        if self.category:
            return f"{self.name} ({self.category.name})"
        return self.name

class Product(models.Model):
    name = models.CharField(max_length=255, unique=True, db_index=True)
    description = models.TextField(blank=True, null=True)
    
    TYPE_CHOICES = [
        ('product', 'Storable Product'),
        ('service', 'Service'),
        ('consu', 'Consumable'),
    ]
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='product')
    category = models.CharField(max_length=100, default='All')
    
    list_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    standard_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    
    # Linked UoM
    uom = models.ForeignKey(Uom, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Unit of Measure")
    
    tracking = models.BooleanField(default=True)
    
    # Accounting Properties
    hsn_code = models.CharField(max_length=20, blank=True, help_text="Harmonized System Code")
    taxes = models.ManyToManyField('accounts.Tax', blank=True, limit_choices_to={'type_tax_use': 'sale'}, verbose_name="Customer Taxes")
    
    property_account_income = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='product_income_set', help_text="Account for Sales Revenue")
    property_account_expense = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='product_expense_set', help_text="Account for Cost of Goods Sold")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

class StockLocation(models.Model):
    name = models.CharField(max_length=100)
    USAGE_CHOICES = [
        ('internal', 'Internal Location'),
        ('customer', 'Customer Location'),
        ('supplier', 'Vendor Location'),
        ('inventory', 'Inventory Loss'),
        ('transit', 'Transit Location'),
    ]
    usage = models.CharField(max_length=20, choices=USAGE_CHOICES, default='internal')
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True)
    
    def __str__(self):
        return self.name

class StockMove(models.Model):
    name = models.CharField(max_length=100, default="New")
    date = models.DateTimeField(auto_now_add=True)
    
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    uom = models.ForeignKey('Uom', on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'))
    
    location = models.ForeignKey(StockLocation, on_delete=models.CASCADE, related_name='moves_from')
    location_dest = models.ForeignKey(StockLocation, on_delete=models.CASCADE, related_name='moves_to')
    
    STATE_CHOICES = [
        ('draft', 'Draft'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
    ]
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default='draft')
    
    def process(self):
        if self.state == 'draft':
            # Convert to Base Units
            from decimal import Decimal
            ratio = self.uom.ratio if self.uom else Decimal('1.0')
            qty_base = self.quantity * ratio
            
            # Update Source (decrease)
            if self.location.usage == 'internal':
                quant, _ = StockQuant.objects.get_or_create(product=self.product, location=self.location)
                quant.quantity -= qty_base
                quant.save()
                
            # Update Dest (increase)
            if self.location_dest.usage == 'internal':
                quant_dest, _ = StockQuant.objects.get_or_create(product=self.product, location=self.location_dest)
                quant_dest.quantity += qty_base
                quant_dest.save()
                
            self.state = 'done'
            self.save()
            
    def __str__(self):
        return f"{self.name}: {self.product.name} ({self.quantity})"

class StockQuant(models.Model):
    """Current stock level"""
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    location = models.ForeignKey(StockLocation, on_delete=models.CASCADE)
    uom = models.ForeignKey('inventory.Uom', on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'))
    
    class Meta:
        unique_together = ('product', 'location')
        verbose_name = "Current Stock"
        verbose_name_plural = "Current Stock"
        
    def __str__(self):
        return f"{self.product.name} @ {self.location.name}: {self.quantity}"
