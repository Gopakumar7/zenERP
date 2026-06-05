from django.db import models
from decimal import Decimal
from simple_history.models import HistoricalRecords
from core.models import TenantModel
import sys

class Uom(TenantModel):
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

def _get_default_income_account():
    try:
        from django.db import connection
        from core.models import CompanyConfiguration
        from accounts.models import Account
        if 'core_companyconfiguration' not in connection.introspection.table_names():
            return None
        acc_id = CompanyConfiguration.get_solo().default_account_income_id
        if acc_id is not None: return acc_id
        if 'accounts_account' not in connection.introspection.table_names():
            return None
        return Account.objects.get(code='400000').id
    except Exception: return None

def _get_default_expense_account():
    try:
        from django.db import connection
        from core.models import CompanyConfiguration
        from accounts.models import Account
        if 'core_companyconfiguration' not in connection.introspection.table_names():
            return None
        acc_id = CompanyConfiguration.get_solo().default_account_expense_id
        if acc_id is not None: return acc_id
        if 'accounts_account' not in connection.introspection.table_names():
            return None
        return Account.objects.get(code='600000').id
    except Exception: return None

def _get_default_stock_account():
    try:
        from django.db import connection
        from core.models import CompanyConfiguration
        from accounts.models import Account
        if 'core_companyconfiguration' not in connection.introspection.table_names():
            return None
        acc_id = CompanyConfiguration.get_solo().default_account_stock_id
        if acc_id is not None: return acc_id
        if 'accounts_account' not in connection.introspection.table_names():
            return None
        return Account.objects.get(code='100100').id
    except Exception: return None

def _get_default_stock_in_account():
    try:
        from django.db import connection
        from core.models import CompanyConfiguration
        from accounts.models import Account
        if 'core_companyconfiguration' not in connection.introspection.table_names():
            return None
        acc_id = CompanyConfiguration.get_solo().default_account_stock_in_id
        if acc_id is not None: return acc_id
        if 'accounts_account' not in connection.introspection.table_names():
            return None
        return Account.objects.get(code='200100').id
    except Exception: return None

def _get_default_stock_out_account():
    try:
        from django.db import connection
        from core.models import CompanyConfiguration
        from accounts.models import Account
        if 'core_companyconfiguration' not in connection.introspection.table_names():
            return None
        acc_id = CompanyConfiguration.get_solo().default_account_stock_out_id
        if acc_id is not None: return acc_id
        if 'accounts_account' not in connection.introspection.table_names():
            return None
        return Account.objects.get(code='100100').id
    except Exception: return None

class Product(TenantModel):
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
    standard_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'), verbose_name="Purchase Price")
    minimum_cost = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'), verbose_name="Minimum Cost (Inc. Tax)")
    
    # Linked UoM
    uom = models.ForeignKey(Uom, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Unit of Measure")
    
    tracking = models.BooleanField(default=True)
    
    # Accounting Properties
    hsn_code = models.CharField(max_length=20, blank=True, help_text="Harmonized System Code")
    taxes = models.ManyToManyField('accounts.Tax', blank=True, limit_choices_to={'type_tax_use': 'sale'}, verbose_name="Customer Taxes")
    
    property_account_income = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='product_income_set', help_text="Account for Sales Revenue", default=_get_default_income_account)
    property_account_expense = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='product_expense_set', help_text="Account for Cost of Goods Sold", default=_get_default_expense_account)
    
    # Stock Valuation
    property_account_stock = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='product_stock_set', help_text="Asset Account for Current Stock Value", default=_get_default_stock_account)
    property_account_stock_in = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='product_stock_in_set', help_text="Interim Account for Incoming Stock", default=_get_default_stock_in_account)
    property_account_stock_out = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='product_stock_out_set', help_text="Interim Account for Outgoing Stock", default=_get_default_stock_out_account)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.uom:
            self.uom, _ = Uom.objects.get_or_create(name='Unit')
            
        # Robust Account Fallback (v8.27)
        from core.models import CompanyConfiguration
        from accounts.models import Account
        config = CompanyConfiguration.get_solo()
        if not self.property_account_income:
            self.property_account_income = config.default_account_income or Account.objects.filter(code='400000').first()
        if not self.property_account_expense:
            self.property_account_expense = config.default_account_expense or Account.objects.filter(code='600000').first()
        if not self.property_account_stock:
            self.property_account_stock = config.default_account_stock or Account.objects.filter(code='100100').first()
        if not self.property_account_stock_in:
            self.property_account_stock_in = config.default_account_stock_in or Account.objects.filter(code='200100').first()
        if not self.property_account_stock_out:
            self.property_account_stock_out = config.default_account_stock_out or Account.objects.filter(code='100100').first()

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class ProductSupplierInfo(TenantModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='supplier_info_set')
    # Use string reference to avoid circular import since Vendor is in purchase app
    vendor = models.ForeignKey('purchase.Vendor', on_delete=models.CASCADE)
    uom = models.ForeignKey(Uom, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Unit of Measure")
    price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'), verbose_name="Purchase Price")
    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Vendor Pricing"
        verbose_name_plural = "Vendor Pricing"
        unique_together = ('product', 'vendor', 'uom')

    def save(self, *args, **kwargs):
        print(f"DEBUG: Saving Supplier Info for product {self.product.name} (ID: {self.pk})", flush=True)
        if not self.uom:
            unit_uom, _ = Uom.objects.get_or_create(name='Unit')
            # Check if a record with this product, vendor, and 'Unit' already exists
            # to avoid DuplicateKey errors if the DB already has one.
            if self.pk is None: # Only for new records
                existing = ProductSupplierInfo.objects.filter(
                    product=self.product,
                    vendor=self.vendor,
                    uom=unit_uom
                ).exists()
                if not existing:
                    self.uom = unit_uom
            else:
                self.uom = unit_uom
        
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.vendor.name} - {self.product.name} ({self.uom.name}) = {self.price}"

class Batch(TenantModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='batches')
    name = models.CharField(max_length=100)
    purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Batch / Lot"
        verbose_name_plural = "Batches / Lots"
        unique_together = ('product', 'name')

    def __str__(self):
        return f"{self.product.name} - {self.name} ({self.purchase_cost})"

class StockLocation(TenantModel):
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

class StockMove(TenantModel):
    name = models.CharField(max_length=100, default="New")
    date = models.DateTimeField(auto_now_add=True)
    
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    batch = models.ForeignKey(Batch, on_delete=models.SET_NULL, null=True, blank=True)
    uom = models.ForeignKey('Uom', on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=0)
    
    location = models.ForeignKey(StockLocation, on_delete=models.CASCADE, related_name='moves_from')
    location_dest = models.ForeignKey(StockLocation, on_delete=models.CASCADE, related_name='moves_to')
    
    STATE_CHOICES = [
        ('draft', 'Draft'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
    ]
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default='draft')
    
    history = HistoricalRecords()
    
    def process(self):
        from .services import process_stock_move
        process_stock_move(self)
            
    def __str__(self):
        return f"{self.name}: {self.product.name} ({self.quantity})"

class StockQuant(TenantModel):
    """Current stock level"""
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    location = models.ForeignKey(StockLocation, on_delete=models.CASCADE)
    batch = models.ForeignKey(Batch, on_delete=models.SET_NULL, null=True, blank=True)
    uom = models.ForeignKey('inventory.Uom', on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.IntegerField(default=0)  # Can go negative (no stock restriction)
    
    class Meta:
        unique_together = ('product', 'location', 'batch')
        verbose_name = "Current Stock"
        verbose_name_plural = "Current Stock"
        
    def __str__(self):
        return f"{self.product.name} @ {self.location.name}: {self.quantity}"

class ReorderingRule(TenantModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    location = models.ForeignKey(StockLocation, on_delete=models.CASCADE, limit_choices_to={'usage': 'internal'})
    min_qty = models.PositiveIntegerField(help_text="Minimum Quantity to trigger order")
    max_qty = models.PositiveIntegerField(help_text="Target Quantity after order")
    vendor = models.ForeignKey('purchase.Vendor', on_delete=models.SET_NULL, null=True, blank=True)
    
    active = models.BooleanField(default=True)
    
    def __str__(self):
        return f"{self.product.name}: Min {self.min_qty} -> Max {self.max_qty}"


