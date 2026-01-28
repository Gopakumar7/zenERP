from django.db import models
from inventory.models import Product, StockLocation, Uom, StockMove, StockQuant
from django.utils import timezone
from decimal import Decimal

class Vendor(models.Model):
    name = models.CharField(max_length=255)
    vendor_code = models.CharField(max_length=50, unique=True, blank=True, null=True)
    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)
    
    address_line1 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, blank=True)
    
    tax_number = models.CharField(max_length=50, blank=True)
    bank_details = models.TextField(blank=True, help_text="Bank Name, Account No, IBAN")
    
    payment_terms = models.CharField(max_length=100, blank=True)
    
    # Accounting
    property_account_payable = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='vendor_payable_set', help_text="Account for Vendor Debt (Payable)")
    property_account_receivable = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='vendor_receivable_set', help_text="Account for Vendor Refunds")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.vendor_code:
             self.vendor_code = f"VEND/{timezone.now().year}/{str(Vendor.objects.count() + 1).zfill(4)}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class PurchaseOrder(models.Model):
    name = models.CharField(max_length=100, unique=True, default="New", editable=False)
    vendor = models.ForeignKey(Vendor, on_delete=models.CASCADE)
    date_order = models.DateTimeField(default=timezone.now)
    
    # Workflow tracking
    sent_date = models.DateTimeField(null=True, blank=True)
    # Lazy reference to user model to avoid circular imports or direct dependency on 'access_control'
    sent_by = models.ForeignKey('access_control.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='po_sent')

    STATE_CHOICES = [
        ('draft', 'RFP Draft'),
        ('sent', 'RFP Sent'),
        ('purchase', 'Purchase Order'),
        ('done', 'Locked'),
        ('cancel', 'Cancelled'),
    ]
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default='draft')
    amount_total = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    
    def save(self, *args, **kwargs):
        # 1. Recalculate Total if PK exists (Lines exist)
        if self.pk:
            # Aggregate or loop? Loop is safer for computed fields on lines
            # But line.save() calls order.save(), infinite recursion risk!
            # Pattern: Line saves -> Updates self -> updates Order Total -> Order Save (without lines loop)
            # OR: Order Save -> Loops lines -> Updates total. 
            # Better: Order Save calculates total.
            
            # Simple Sum
            total = sum(line.subtotal for line in self.lines.all())
            self.amount_total = total
            
        if self.name == "New":
            year = timezone.now().year
            count = PurchaseOrder.objects.filter(date_order__year=year).count() + 1
            self.name = f"PO/{year}/{str(count).zfill(4)}"
            
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class PurchaseOrderLine(models.Model):
    order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='lines')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    description = models.CharField(max_length=255, blank=True)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('1.0'))
    uom = models.ForeignKey(Uom, on_delete=models.SET_NULL, null=True, blank=True)
    price_unit = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.0'))
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'))

    def save(self, *args, **kwargs):
        # Auto-fill Price from Product Cost if 0
        if self.price_unit == 0 and self.product:
            self.price_unit = self.product.standard_price
            
        self.subtotal = self.quantity * self.price_unit
        super().save(*args, **kwargs)
        
        # Trigger Parent Update
        # We need to save the parent *without* recursion. 
        # But parent.save() calculates total from DB lines. This line IS in DB now.
        # So parent.save() is safe IF parent.save() doesn't save lines.
        self.order.save()

class GoodsReceipt(models.Model):
    name = models.CharField(max_length=100, unique=True, default="New", editable=False)
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='receipts')
    date_done = models.DateTimeField(auto_now_add=True)
    
    STATE_CHOICES = [
        ('draft', 'Draft'),
        ('done', 'Done'),
    ]
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default='draft')
    
    def process_receipt(self):
        """Moves stock from Vendor Location to Main Warehouse"""
        if self.state == 'done': 
            return
            
        # Get/Create Vendor Location
        vendor_loc, _ = StockLocation.objects.get_or_create(name="Vendors", defaults={'usage': 'supplier'})
        
        # Get Main Warehouse (Internal)
        warehouse = StockLocation.objects.filter(usage='internal').first()
        if not warehouse:
            warehouse = StockLocation.objects.create(name="Main Warehouse", usage="internal")
            
        for line in self.purchase_order.lines.all():
            StockMove.objects.create(
                name=f"GRN {self.name}",
                product=line.product,
                quantity=line.quantity,
                uom=line.uom,
                location=vendor_loc,    # Source: Vendor
                location_dest=warehouse,# Dest: Warehouse
                state='draft' # Create as Draft to enable process() logic
            ).process()
            
        self.state = 'done'
        self.save()
        
    def save(self, *args, **kwargs):
        if self.name == "New":
            # Extract suffix safely
            parts = self.purchase_order.name.split('/')
            suffix = parts[-1] if len(parts) >= 3 else str(self.purchase_order.id)
            
            base_name = f"GRN/{suffix}/{timezone.now().strftime('%d%m')}"
            
            # Ensure Uniqueness
            final_name = base_name
            counter = 1
            while GoodsReceipt.objects.filter(name=final_name).exists():
                counter += 1
                final_name = f"{base_name}-{counter}"
                
            self.name = final_name
        super().save(*args, **kwargs)

class VendorBill(models.Model):
    name = models.CharField(max_length=100, unique=True, default="New", editable=False)
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.SET_NULL, null=True, blank=True, related_name='bills')
    vendor = models.ForeignKey(Vendor, on_delete=models.SET_NULL, null=True, blank=True) # Redundant but useful if no PO
    date_bill = models.DateTimeField(default=timezone.now)
    vendor_reference = models.CharField(max_length=100, blank=True, help_text="Vendor's Invoice No")
    
    STATE_CHOICES = [
        ('draft', 'Draft'),
        ('posted', 'Posted'),
        ('paid', 'Paid'),
    ]
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default='draft')
    amount_total = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    
    def save(self, *args, **kwargs):
        if self.name == "New":
            self.name = f"BILL/{timezone.now().year}/{str(VendorBill.objects.count() + 1).zfill(4)}"
        
        # Auto-sync vendor from PO if missing
        if not self.vendor and self.purchase_order:
            self.vendor = self.purchase_order.vendor

        # Calculate Total
        if self.pk:
            total = Decimal('0.0')
            for line in self.lines.all():
                line.compute_taxes()
                total += line.price_total
            self.amount_total = total

        super().save(*args, **kwargs)

    def action_post(self):
        """
        Post Bill to Accounts.
        Dr Expenses
        Dr Input Tax
        Cr Payable
        """
        if self.state == 'posted':
            return
            
        if not self.vendor:
            raise ValueError("Vendor is required.")
            
        payable_acct = self.vendor.property_account_payable
        if not payable_acct:
            raise ValueError(f"Vendor {self.vendor.name} has no Payable Account set.")
            
        from accounts.models import Journal, JournalEntry, JournalItem
        journal = Journal.objects.filter(type='purchase').first()
        if not journal:
            raise ValueError("No Purchase Journal defined (Type='purchase').")
            
        entry = JournalEntry.objects.create(
            date=self.date_bill,
            journal=journal,
            ref=f"{self.name} {self.vendor_reference}",
            state='draft'
        )
        
        total_debit = Decimal('0.0')
        
        for line in self.lines.all():
            product = line.product
            expense_acct = product.property_account_expense
            if not expense_acct:
                raise ValueError(f"Product {product.name} has no Expense Account set.")
            
            # Debit Expense (Base)
            JournalItem.objects.create(
                entry=entry,
                account=expense_acct,
                label=f"{self.name} - {product.name}",
                debit=line.price_subtotal,
                credit=0
            )
            total_debit += line.price_subtotal
            
            # Debit Tax
            for tax in line.taxes.all():
                if not tax.account: continue # Warning?
                
                tax_amt = Decimal('0.0')
                if tax.amount_type == 'percent':
                     tax_amt = line.price_subtotal * (tax.amount / Decimal('100.0'))
                else:
                     tax_amt = tax.amount * line.quantity
                
                JournalItem.objects.create(
                    entry=entry,
                    account=tax.account, # This should be Input Tax Account (Asset)
                    label=f"{self.name} - {tax.name}",
                    debit=tax_amt,
                    credit=0
                )
                total_debit += tax_amt

        # Credit Payable
        JournalItem.objects.create(
            entry=entry,
            account=payable_acct,
            label=f"{self.name} - Payable",
            credit=total_debit,
            debit=0,
            partner=None # Need Generic Partner field or separate Vendor FK on JournalItem? 
                         # For now, JournalItem usually has 'partner' (FK to Customer?). 
                         # If JournalItem.partner is 'Sales.Customer', we can't link 'Purchase.Vendor'.
                         # Limitation of split apps. 
                         # We will leave partner null for now or duplicate Partner model.
                         # Ideally 'Partner' should be a Core model.
        )
        
        entry.state = 'posted'
        entry.save()
        self.state = 'posted'
        self.save()
        
    def register_payment(self, payment_method_code='cash'):
        """
        Quick Payment Registration.
        """
        if self.state != 'posted':
             raise ValueError("Bill must be Posted to register payment.")
        
        from finance.models import Payment, PaymentMethod
        method = PaymentMethod.objects.filter(code=payment_method_code).first()
        if not method:
             method = PaymentMethod.objects.first()
             
        payment = Payment.objects.create(
            date=timezone.now().date(),
            amount=self.amount_total,
            payment_method=method,
            vendor=self.vendor,
            payment_type='outbound',
            ref=f"Payment for {self.name}",
            state='draft'
        )
        payment.action_post()
        
        self.state = 'paid'
        self.save()

    def __str__(self):
        return f"{self.name} ({self.vendor.name if self.vendor else 'No Vendor'})"

class VendorBillLine(models.Model):
    bill = models.ForeignKey(VendorBill, on_delete=models.CASCADE, related_name='lines')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    description = models.CharField(max_length=255, blank=True)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('1.0'))
    uom = models.ForeignKey(Uom, on_delete=models.SET_NULL, null=True, blank=True)
    price_unit = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.0'))
    
    taxes = models.ManyToManyField('accounts.Tax', blank=True, verbose_name="Taxes")
    
    price_subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'))
    price_tax = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'))
    price_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'))

    def compute_taxes(self):
        # Similar logic to Invoice
        taxes = self.taxes.all()
        base = self.quantity * self.price_unit
        tax_amt = Decimal('0.0')
        
        for tax in taxes:
             # Basic Percent
             if tax.amount_type == 'percent':
                 tax_amt += base * (tax.amount / Decimal('100.0'))
             else:
                 tax_amt += tax.amount * self.quantity
        
        self.price_subtotal = base
        self.price_tax = tax_amt
        self.price_total = base + tax_amt
        self.save()
        
    def save(self, *args, **kwargs):
        if not self.price_subtotal:
             self.price_subtotal = self.quantity * self.price_unit
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.product.name}"
