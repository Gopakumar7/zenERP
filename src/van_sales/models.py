from django.db import models
from django.conf import settings
from inventory.models import StockLocation, Product
from core.models import TenantModel

class VanSession(TenantModel):
    STATE_CHOICES = [
        ('open', 'In Progress'),
        ('closed', 'Closed & Posted'),
    ]

    name = models.CharField(max_length=100, unique=True, default="New", editable=False)
    salesperson = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    van_location = models.ForeignKey(StockLocation, on_delete=models.CASCADE, limit_choices_to={'name__icontains': 'Van'})
    start_date = models.DateTimeField(auto_now_add=True)
    end_date = models.DateTimeField(null=True, blank=True)
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default='open')

    def save(self, *args, **kwargs):
        if self.name == "New":
             # Simple ID generation: VS/001
             count = VanSession.objects.count() + 1
             self.name = f"VS/{str(count).zfill(4)}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} - {self.salesperson.username}"

class VanPayment(TenantModel):
    PAYMENT_METHODS = [
        ('cash', 'Cash'),
        ('bank', 'Bank Transfer'),
        ('check', 'Check'),
    ]

    session = models.ForeignKey(VanSession, on_delete=models.CASCADE, related_name='payments')
    date = models.DateTimeField(auto_now_add=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=20, choices=PAYMENT_METHODS, default='cash')
    reference = models.CharField(max_length=255, blank=True, help_text="e.g. Check No.")

    def __str__(self):
        return f"{self.amount} ({self.method})"

class VanStockTemplate(TenantModel):
    name = models.CharField(max_length=100, unique=True, help_text="e.g. 'Standard Route A Loadout'")
    description = models.TextField(blank=True)
    
    def __str__(self):
        return self.name

class VanStockTemplateLine(TenantModel):
    template = models.ForeignKey(VanStockTemplate, on_delete=models.CASCADE, related_name='lines')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    uom = models.ForeignKey('inventory.Uom', on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    
    class Meta:
        unique_together = ('template', 'product')

    def __str__(self):
        uom_name = self.uom.name if self.uom else "Units"
        return f"{self.product.name}: {self.quantity} {uom_name}"

# PROXY MODEL for "Van Stock Management"
class VanStockLoadUnload(VanStockTemplate):
    """
    Proxy model to rename 'VanStockTemplate' to 'Van Stock Load/Unload'
    in the admin panel.
    """
    class Meta:
        proxy = True
        verbose_name = "Van Stock Load/Unload"
        verbose_name_plural = "Van Stock Load/Unload"
