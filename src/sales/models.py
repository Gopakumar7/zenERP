from django.db import models
from decimal import Decimal
from inventory.models import Product
from datetime import datetime
from django.utils import timezone
from django.conf import settings

class Customer(models.Model):
    name = models.CharField(max_length=255)
    customer_code = models.CharField(max_length=50, unique=True, blank=True, null=True)
    phone = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)
    
    # Address
    address_line1 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    
    tax_number = models.CharField(max_length=50, blank=True, verbose_name="Tax ID/VAT")
    
    CUSTOMER_TYPES = [
        ('individual', 'Individual'),
        ('company', 'Company'),
    ]
    customer_type = models.CharField(max_length=20, choices=CUSTOMER_TYPES, default='individual')
    
    credit_limit = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    credit_days = models.IntegerField(default=0, help_text="Default Credit Days for this customer")
    
    # Accounting Properties
    property_account_receivable = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='customer_receivable_set', help_text="Account for Customer Debt (Receivable)")
    property_account_payable = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='customer_payable_set', help_text="Account for Vendor Debt (Payable)")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.customer_code:
            # Generate Sequence: CUST/YYYY/001
            year = timezone.now().year
            count = Customer.objects.filter(created_at__year=year).count() + 1
            self.customer_code = f"CUST/{year}/{str(count).zfill(4)}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class SaleOrder(models.Model):
    name = models.CharField(max_length=100, unique=True, default="New", editable=False, verbose_name="Sales Order No.")
    date_order = models.DateTimeField(auto_now_add=True)
    customer_name = models.CharField(max_length=255, help_text="Legacy/Walk-in Name") 
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Snapshot fields
    customer_phone = models.CharField(max_length=50, blank=True, help_text="Snapshot at time of quotation")
    customer_address = models.TextField(blank=True, help_text="Snapshot at time of quotation")
    
    # Workflow tracking
    validity_date = models.DateField(null=True, blank=True, verbose_name="Expiration")
    sent_date = models.DateTimeField(null=True, blank=True)
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='quotations_sent')
    
    STATE_CHOICES = [
        ('draft', 'Quotation'),
        ('sent', 'Quotation Sent'),
        ('sale', 'Sales Order'),
        ('paid', 'Paid'),
        ('cancel', 'Cancelled'),
    ]
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default='draft')
    
    PAYMENT_METHODS = [
        ('cash', 'Cash'),
        ('bank', 'Bank Transfer'),
        ('card', 'Card'),
        ('upi', 'UPI'),
    ]
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS, default='cash')

    amount_tax = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, db_column='tax_amount') 
    amount_total = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    
    class Meta:
        verbose_name = "Quotation / Order"

    def save(self, *args, **kwargs):
        if self.name == "New":
            year = timezone.now().year
            count = SaleOrder.objects.filter(date_order__year=year).count() + 1
            new_name = f"SO/{year}/{str(count).zfill(3)}"
            while SaleOrder.objects.filter(name=new_name).exists():
                count += 1
                new_name = f"SO/{year}/{str(count).zfill(3)}"
            self.name = new_name
            
        from core.models import CompanyConfiguration
        from decimal import Decimal
        
        config = CompanyConfiguration.get_solo()
        tax_rate = config.tax_percentage
        
        if self.amount_total > 0 and self.amount_tax == 0:
             self.amount_tax = self.amount_total * (tax_rate / Decimal('100.0'))
             self.amount_total += self.amount_tax

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class SaleOrderLine(models.Model):
    order = models.ForeignKey(SaleOrder, on_delete=models.CASCADE, related_name='lines')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    description = models.CharField(max_length=255, blank=True)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('1.0'))
    uom = models.ForeignKey('inventory.Uom', on_delete=models.SET_NULL, null=True, blank=True)
    price_unit = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.0'))
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'))

    def save(self, *args, **kwargs):
        self.subtotal = self.quantity * self.price_unit
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.product.name} ({self.quantity})"

class Invoice(models.Model):
    name = models.CharField(max_length=100, unique=True, default="New", editable=False)
    date_invoice = models.DateTimeField(auto_now_add=True)
    customer_name = models.CharField(max_length=255)
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True)
    
    PAYMENT_METHODS = [
        ('cash', 'Cash'),
        ('bank', 'Bank Transfer'),
        ('card', 'Card'),
        ('upi', 'UPI'),
    ]
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS, default='cash')
    
    TYPE_CHOICES = [
        ('out_invoice', 'Customer Invoice'),
        ('out_refund', 'Credit Note'),
    ]
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='out_invoice', verbose_name="Type")
    
    STATE_CHOICES = [
        ('draft', 'Draft'),
        ('posted', 'Posted'),
        ('paid', 'Paid'),
    ]
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default='draft')
    amount_total = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    
    def save(self, *args, **kwargs):
        if self.name == "New":
            year = timezone.now().year
            
            # Sequence Prefix based on Type
            prefix = "INV"
            if self.type == 'out_refund':
                prefix = "CN"
            
            # Count distinct for each type? Or shared?
            # Standard: Shared sequence is safer for audit, but separate prefixes usually imply separate sequences.
            # Let's use separate sequences for CN and INV.
            count = Invoice.objects.filter(date_invoice__year=year, type=self.type).count() + 1
            new_name = f"{prefix}/{year}/{str(count).zfill(4)}"
            
            # Collision check
            while Invoice.objects.filter(name=new_name).exists():
                count += 1
                new_name = f"{prefix}/{year}/{str(count).zfill(4)}"
            
            self.name = new_name
            
        # Calculate Total
        
        # Calculate Total
        if self.pk:
            total = Decimal('0.0')
            for line in self.lines.all():
                line.compute_taxes()
                total += line.price_total
            self.amount_total = total
            
        super().save(*args, **kwargs)

    def action_invoice_post(self):
        if self.state == 'posted':
            return
            
        if not self.customer:
            raise ValueError("Customer is required for posting.")

        # 1. Identification of Accounts
        receivable_acct = self.customer.property_account_receivable
        if not receivable_acct:
            raise ValueError(f"Customer {self.customer.name} has no Receivable Account set.")
            
        # 2. Find Sales Journal
        # Credit Note might use a separate Refund Journal? Standard Odoo uses same Sales Journal (SCNJ).
        # Let's assume same journal for now.
        from accounts.models import Journal, JournalEntry, JournalItem
        journal = Journal.objects.filter(type='sale').first()
        if not journal:
            raise ValueError("No Sales Journal defined (Type='sale').")

        # 3. Create Entry Header
        entry = JournalEntry.objects.create(
            date=self.date_invoice,
            journal=journal,
            ref=self.name,
            state='draft'
        )

        total_lines_amount = Decimal('0.0') # Total of lines (Tax Exclusive usually)
        
        # 4. Create Income Items
        # Invoice: Credit Income
        # Refund: Debit Income
        is_refund = (self.type == 'out_refund')
        
        for line in self.lines.all():
            product = line.product
            income_acct = product.property_account_income
            if not income_acct:
                 raise ValueError(f"Product {product.name} has no Income Account set.")
            
            amount_income = line.price_subtotal 
            
            # Determine Side
            debit = amount_income if is_refund else 0
            credit = 0 if is_refund else amount_income
            
            JournalItem.objects.create(
                entry=entry,
                account=income_acct,
                label=f"{self.name} - {product.name}",
                debit=debit,
                credit=credit
            )
            total_lines_amount += amount_income
            
            # Tax Items
            taxes = line.taxes.all()
            base_amount = line.price_subtotal 
            
            for tax in taxes:
                if not tax.account:
                    raise ValueError(f"Tax {tax.name} has no Account set.")
                
                this_tax_amt = Decimal('0.0')
                if tax.amount_type == 'percent':
                     this_tax_amt = base_amount * (tax.amount / Decimal('100.0'))
                else: 
                     this_tax_amt = tax.amount * line.quantity
                
                # Invoice: Credit Tax Payable
                # Refund: Debit Tax Payable
                tax_debit = this_tax_amt if is_refund else 0
                tax_credit = 0 if is_refund else this_tax_amt
                
                JournalItem.objects.create(
                    entry=entry,
                    account=tax.account,
                    label=f"{self.name} - {tax.name}",
                    debit=tax_debit,
                    credit=tax_credit
                )
                total_lines_amount += this_tax_amt

        # 5. Create Receivable Item
        # Invoice: Debit Receivable
        # Refund: Credit Receivable
        total_receivable = total_lines_amount
        
        recv_debit = 0 if is_refund else total_receivable
        recv_credit = total_receivable if is_refund else 0
        
        JournalItem.objects.create(
            entry=entry,
            account=receivable_acct,
            label=f"{self.name} - Customer Debt",
            debit=recv_debit,
            credit=recv_credit,
            partner=self.customer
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
             raise ValueError("Invoice must be Posted to register payment.")
        
        from finance.models import Payment, PaymentMethod
        method = PaymentMethod.objects.filter(code=payment_method_code).first()
        if not method:
             method = PaymentMethod.objects.first()
             
        payment = Payment.objects.create(
            date=timezone.now().date(),
            amount=self.amount_total,
            payment_method=method,
            partner=self.customer,
            payment_type='inbound',
            ref=f"Payment for {self.name}",
            state='draft'
        )
        payment.action_post()
        
        self.state = 'paid'
        self.save()

    def __str__(self):
        return self.name

class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='lines')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    description = models.CharField(max_length=255, blank=True)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('1.0'))
    uom = models.ForeignKey('inventory.Uom', on_delete=models.SET_NULL, null=True, blank=True)
    price_unit = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.0'))
    
    # Taxes
    taxes = models.ManyToManyField('accounts.Tax', blank=True, verbose_name="Taxes")
    
    # Financial fields
    price_subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Subtotal (Excl. Tax)")
    price_tax = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Tax Amount")
    price_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Total (Incl. Tax)")

    # Deprecated/Alias
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'))

    def compute_taxes(self):
        """
        Compute tax amount based on selected taxes.
        """
        taxes_to_apply = []
        if self.pk:
            taxes_to_apply = list(self.taxes.all())
        
        # If no taxes on line, try to fetch from Product DEFAULT (Auto-apply)
        if not taxes_to_apply and self.product.taxes.exists():
            # This is a bit risky during 'compute', better done on creation.
            # But let's support it for now.
            taxes_to_apply = list(self.product.taxes.all())
            # We can't set m2m here without saving, so we just calculate.
        
        base_amount = self.quantity * self.price_unit
        tax_amount = Decimal('0.0')
        
        for tax in taxes_to_apply:
            if tax.type_tax_use != 'sale':
                continue
                
            if tax.amount_type == 'percent':
                # Simple Logic: Exclude -> Include
                if not tax.price_include:
                     tax_amount += base_amount * (tax.amount / Decimal('100.0'))
                else:
                     # Price Include Logic: Base = Total / (1 + Rate)
                     # Tax = Total - Base
                     # This reduces base_amount for the line! 
                     # For simplicity, let's assume Excluded for now to match Requirement 1
                     # If Included, update price_subtotal
                     base_excl = base_amount / (Decimal(1) + (tax.amount / Decimal('100.0')))
                     split_tax = base_amount - base_excl
                     tax_amount += split_tax
                     base_amount = base_excl # Update base for next calc? or parallel?
                     # Parallel usually for GST.
            elif tax.amount_type == 'fixed':
                tax_amount += tax.amount * self.quantity
        
        self.price_tax = tax_amount
        self.price_subtotal = base_amount # Should be Excluded Base
        self.price_total = self.price_subtotal + self.price_tax
        self.subtotal = self.price_subtotal # Alias
        self.save()

    def save(self, *args, **kwargs):
        if not self.price_subtotal:
             self.price_subtotal = self.quantity * self.price_unit
        self.subtotal = self.price_subtotal
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.product.name} ({self.quantity})"
