from django.db import models
from django.utils import timezone

class Product(models.Model):
    product_code = models.CharField(max_length=50, unique=True)
    product_name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    category_id = models.IntegerField(null=True)
    brand = models.CharField(max_length=100, blank=True)
    barcode = models.CharField(max_length=100, blank=True)
    
    TYPE_CHOICES = [('inventory', 'Inventory'), ('service', 'Service')]
    product_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='inventory')
    status = models.CharField(max_length=20, default='active')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class ProductPrice(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='prices')
    price_type = models.CharField(max_length=50) # retail, wholesale
    currency = models.CharField(max_length=10, default='USD')
    price = models.DecimalField(max_digits=12, decimal_places=2)
    effective_from = models.DateField(default=timezone.now)

class ProductAccount(models.Model):
    product = models.OneToOneField(Product, on_delete=models.CASCADE, related_name='accounts')
    sales_account_id = models.IntegerField()
    cogs_account_id = models.IntegerField()
    inventory_account_id = models.IntegerField()
    purchase_account_id = models.IntegerField()
    sales_return_account_id = models.IntegerField()
    inventory_adjustment_account_id = models.IntegerField()

class ProductLot(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='lots')
    lot_number = models.CharField(max_length=100, unique=True)
    purchase_cost = models.DecimalField(max_digits=12, decimal_places=2)
    manufacture_date = models.DateField()
    expiry_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class Warehouse(models.Model):
    warehouse_name = models.CharField(max_length=100)
    location = models.CharField(max_length=255)

class WarehouseStock(models.Model):
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    lot = models.ForeignKey(ProductLot, on_delete=models.CASCADE)
    quantity_on_hand = models.IntegerField(default=0)
    reserved_quantity = models.IntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def available_quantity(self):
        return self.quantity_on_hand - self.reserved_quantity

class InventoryTransaction(models.Model):
    TRANSACTION_TYPES = [
        ('PURCHASE', 'Purchase'),
        ('SALE', 'Sale'),
        ('ADJUSTMENT', 'Adjustment'),
        ('TRANSFER', 'Transfer'),
        ('RETURN', 'Return')
    ]
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    lot = models.ForeignKey(ProductLot, on_delete=models.CASCADE)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.CASCADE)
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES)
    quantity = models.IntegerField() # Positive for incoming, Negative for outgoing
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2)
    reference_type = models.CharField(max_length=50) # 'sales_order', 'purchase_order'
    reference_id = models.IntegerField()
    transaction_date = models.DateTimeField(default=timezone.now)

class JournalEntry(models.Model):
    journal_date = models.DateField(default=timezone.now)
    reference_type = models.CharField(max_length=50)
    reference_id = models.IntegerField()
    description = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

class JournalLine(models.Model):
    journal = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name='lines')
    account_id = models.IntegerField()
    debit = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    credit = models.DecimalField(max_digits=12, decimal_places=2, default=0)
