from django.db import models
from decimal import Decimal
from inventory.models import Product
from datetime import datetime
from django.utils import timezone
from django.utils import timezone
from django.conf import settings
from simple_history.models import HistoricalRecords
from core.models import TenantModel

def _get_default_customer_receivable_account():
    try:
        from django.db import connection
        from accounts.models import Account
        if 'accounts_account' not in connection.introspection.table_names():
            return None
        acc = Account.objects.filter(code='110000').first()
        if not acc: acc = Account.objects.filter(account_type__type='receivable').exclude(name__icontains='test').first()
        return acc.id if acc else None
    except Exception:
        return None

def _get_default_customer_payable_account():
    try:
        from django.db import connection
        from accounts.models import Account
        if 'accounts_account' not in connection.introspection.table_names():
            return None
        acc = Account.objects.filter(code='210000').first()
        if not acc: acc = Account.objects.filter(account_type__type='payable').exclude(name__icontains='test').first()
        return acc.id if acc else None
    except Exception:
        return None

class Customer(TenantModel):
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

    # Billing Address
    billing_same_as_shipping = models.BooleanField(default=True, verbose_name="Billing address same as shipping")
    billing_address_line1 = models.CharField(max_length=255, blank=True, verbose_name="Billing Address Line 1")
    billing_city = models.CharField(max_length=100, blank=True, verbose_name="Billing City")
    billing_state = models.CharField(max_length=100, blank=True, verbose_name="Billing State")
    billing_country = models.CharField(max_length=100, blank=True, verbose_name="Billing Country")
    billing_postal_code = models.CharField(max_length=20, blank=True, verbose_name="Billing Postal Code")
    
    CUSTOMER_TYPES = [
        ('individual', 'Individual'),
        ('company', 'Company'),
    ]
    customer_type = models.CharField(max_length=20, choices=CUSTOMER_TYPES, default='individual')
    
    credit_limit = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    credit_days = models.IntegerField(default=0, help_text="Default Credit Days for this customer")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Accounting
    property_account_receivable = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, related_name='customer_receivable_set', help_text="Account for Customer Debt (Receivable)", default=_get_default_customer_receivable_account)
    property_account_payable = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, related_name='customer_payable_set', help_text="Account for Customer Refunds", default=_get_default_customer_payable_account)

    def save(self, *args, **kwargs):
        if not self.customer_code:
            # Generate Sequence: CUST/YYYY/001
            year = timezone.now().year
            count = Customer.objects.filter(created_at__year=year).count() + 1
            self.customer_code = f"CUST/{year}/{str(count).zfill(4)}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class SaleOrder(TenantModel):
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

    history = HistoricalRecords()

    def save(self, *args, **kwargs):
        if self.name == "New":
            from core.models import Sequence
            self.name = Sequence.next_code('sale.order')
            
        if self.pk:
            # Recalculate Tax from Lines
            total_tax = Decimal('0.0')
            total_amount = Decimal('0.0')
            
            for line in self.lines.all():
                line_tax = Decimal('0.0')
                # Multi-Tax Logic (v10.34)
                if line.pk:
                    for tax in line.taxes.all():
                        if tax.amount_type == 'percent':
                            line_tax += line.subtotal * (tax.amount / Decimal('100.0'))
                        elif tax.amount_type == 'fixed':
                            line_tax += tax.amount * line.quantity
                    
                total_tax += line_tax
                total_amount += line.subtotal + line_tax
            
            self.amount_tax = total_tax
            self.amount_total = total_amount
            
            # CAUTION: This loop requires 'lines' to be saved first.
            # If we rely on this, we might have issues if save is called before lines.
            pass

        # Detect State Change to 'sale' (Confirmation)
        if self.pk and self.state == 'sale':
            # Check previous state
            old = SaleOrder.objects.filter(pk=self.pk).first()
            if old and old.state in ['draft', 'sent']:
                 # --- Credit Limit Check ---
                 if self.customer and self.customer.credit_limit > 0:
                     from django.apps import apps
                     from django.db.models import Sum
                     from django.core.exceptions import ValidationError
                     
                     Invoice = apps.get_model('sales', 'Invoice')
                     # Calculate Unpaid Invoices
                     unpaid_sum = Invoice.objects.filter(
                         customer=self.customer,
                         state='posted'
                     ).aggregate(Sum('amount_total'))['amount_total__sum'] or Decimal('0.0')
                     
                     if (unpaid_sum + self.amount_total) > self.customer.credit_limit:
                         raise ValidationError(f"Credit Limit Exceeded! Current Debt: {unpaid_sum}, Order Amount: {self.amount_total}, Limit: {self.customer.credit_limit}")
                 
                 pass # Service call needs to happen. 
                 # Ideally, we call service.confirm_sale_order(self.id).
                 # BUT, save() is inside transaction potentially.
                 # To avoid recursion if service calls save(), we need care.
                 # Service updates state. So if we are here manually setting state='sale',
                 # we should trigger the REST of the logic.
                 from .services import confirm_sale_order
                 # confirm_sale_order re-saves. 
                 # Let's just create moves here directly or call a partial internal method.
                 # Better: Call service AFTER save (e.g. via transaction.on_commit or simple if check).
                 # ACTUALLY, the Service sets state='sale'.
                 # So if USER sets 'sale' in Admin, we want to run the reservation logic.
                 
                 # Logic: We cannot fully invoke confirm_sale_order because it checks state.
                 # Let's extract move creation to utilities or just allow the service to be the ONLY way?
                 # Admin Action is preferred. But if we must support direct save:
                 
                 # Let's just create the moves if they don't exist?
                 from inventory.models import StockMove, StockLocation
                 # Check if moves exist (more precise check)
                 if not StockMove.objects.filter(name__startswith=f"{self.name}:").exists():
                     # Replicate Service Logic (or import it if cleanly separated)
                     # ideally confirm_sale_order should be the only entry point.
                     # But for quick fix:
                     stock_loc = StockLocation.objects.filter(usage='internal').first()
                     cust_loc = StockLocation.objects.filter(usage='customer').first()
                     if not cust_loc: cust_loc = StockLocation.objects.create(name="Customers", usage="customer")
                     
                     if stock_loc:
                        for line in self.lines.all():
                            if line.product.type == 'product':
                                StockMove.objects.create(
                                    name=f"{self.name}: {line.product.name}",
                                    product=line.product,
                                    quantity=line.quantity,
                                    uom=line.uom,
                                    location=stock_loc,
                                    location_dest=cust_loc,
                                    state='draft', # Immediate Delivery
                                ).process()
                 # --- Accounting Entry creation ---
                 self._create_accounting_entry()

        super().save(*args, **kwargs)

    def _create_accounting_entry(self):
        """
        Create Journal Entry when Sales Order is confirmed (v10.14).
        Ensures confirmed orders appear in Aged Receivables.
        """
        from accounts.models import Account, Journal, JournalEntry, JournalItem
        
        # 1. Identification of Accounts
        receivable_acct = self.customer.property_account_receivable if self.customer else None
        if not receivable_acct:
            receivable_acct = Account.objects.filter(account_type__type='receivable').first()
        
        if not receivable_acct:
            return # Silent fail or log error
            
        journal = Journal.objects.filter(type='sale').first()
        if not journal:
            return
            
        # Check if entry already exists to avoid duplicates
        if JournalEntry.objects.filter(ref=self.name).exists():
            return

        # 2. Create Header
        entry = JournalEntry.objects.create(
            date=timezone.now(),
            journal=journal,
            ref=self.name,
            name=f"ORD/{self.name}",
            state='posted'
        )

        total_lines_amount = Decimal('0.0')

        # 3. Create Items
        for line in self.lines.all():
            product = line.product
            income_acct = product.property_account_income
            if income_acct:
                JournalItem.objects.create(
                    entry=entry,
                    account=income_acct,
                    label=f"{self.name} - {product.name}",
                    debit=0,
                    credit=line.subtotal
                )
                total_lines_amount += line.subtotal
                
            # Taxes (v10.34 M2M)
            if line.pk:
                for tax in line.taxes.all():
                    if tax.account:
                        tax_amt = Decimal('0.0')
                        if tax.amount_type == 'percent':
                            tax_amt = line.subtotal * (tax.amount / Decimal('100.0'))
                        elif tax.amount_type == 'fixed':
                            tax_amt = tax.amount * line.quantity
                            
                        JournalItem.objects.create(
                            entry=entry,
                            account=tax.account,
                            label=f"{self.name} - {tax.name}",
                            debit=0,
                            credit=tax_amt
                        )
                        total_lines_amount += tax_amt

        # 4. Receivable Item
        JournalItem.objects.create(
            entry=entry,
            account=receivable_acct,
            label=f"{self.name} - Confirmed Order Debt",
            debit=total_lines_amount,
            credit=0,
            partner=self.customer
        )

    def action_confirm(self):
        """
        Confirm Quotation -> Sales Order.
        Trigger stock reservation/delivery.
        """
        if self.state not in ['draft', 'sent']:
            return
            
        self.state = 'sale'
        self.save() # This triggers the stock moves and accounting in save()

    def register_payment(self, payment_method_code='cash'):
        """
        Quick Payment Registration for Confirmed Order.
        """
        if self.state != 'sale':
             raise ValueError("Order must be Confirmed to register payment.")
        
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
        
        # Reconciliation Logic
        from accounts.models import JournalItem
        items_to_reconcile = JournalItem.objects.filter(
            entry__ref=self.name,
            account__account_type__type='receivable',
            reconciled=False
        )
        
        payment.action_post(reconcile_items=items_to_reconcile)
        
        self.state = 'paid'
        self.save()

def get_default_sale_tax():
    try:
        from django.db import connection
        from core.models import CompanyConfiguration
        if 'core_companyconfiguration' not in connection.introspection.table_names():
            return None
        config = CompanyConfiguration.get_solo()
        return config.default_sale_tax_id
    except Exception:
        return None

class SaleOrderLine(TenantModel):
    order = models.ForeignKey(SaleOrder, on_delete=models.CASCADE, related_name='lines')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    description = models.CharField(max_length=255, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    uom = models.ForeignKey('inventory.Uom', on_delete=models.SET_NULL, null=True, blank=True)
    price_unit = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.0'))
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Discount")
    taxes = models.ManyToManyField('accounts.Tax', blank=True, verbose_name="Taxes")

    # v11.0: Batch tracking & Cost fields
    batch = models.ForeignKey('inventory.Batch', on_delete=models.SET_NULL, null=True, blank=True)
    batch_purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'), verbose_name="Batch Cost")
    latest_purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'), verbose_name="Latest Cost")

    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Subtotal (Excl. Tax)")
    price_tax = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Tax Amount")
    price_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Total (Incl. Tax)")

    def clean(self):
        from django.core.exceptions import ValidationError
        if getattr(self, 'product_id', None):
            min_threshold = self.product.minimum_cost
            limit_msg = f"Minimum Cost ({min_threshold})"
            
            # Fallback to Standard Cost
            if min_threshold <= 0 and self.product.standard_price > 0:
                  min_threshold = self.product.standard_price
                  limit_msg = f"Standard Cost ({min_threshold:.2f})"

            if min_threshold > 0:
                # Comparison is now STRICTLY on Base Unit Price (v10.16)
                # User preference: Compare base price entering, without tax inflation.
                price_to_check = self.price_unit
                
                # Still adjust for discount if it's per unit or total
                if self.discount:
                     discount_per_unit = self.discount / (self.quantity if self.quantity else 1)
                     price_to_check -= discount_per_unit

                if price_to_check < min_threshold:
                    raise ValidationError({'price_unit': f"Unit Price ({price_to_check:.2f}) is below {limit_msg}"})

    def save(self, *args, **kwargs):
        if not self.uom:
            from inventory.models import Uom
            self.uom, _ = Uom.objects.get_or_create(name='Unit')
            
        self.subtotal = (self.quantity * self.price_unit) - self.discount
        # Compute Multi-Tax and Total (v10.34)
        tax_amount = Decimal('0.0')
        if self.pk:
            for tax in self.taxes.all():
                 if tax.amount_type == 'percent':
                     if tax.price_include:
                          base = self.subtotal / (1 + tax.amount / Decimal('100.0'))
                          tax_amount += self.subtotal - base
                          self.subtotal = base # Store Exclusive
                     else:
                          tax_amount += self.subtotal * (tax.amount / Decimal('100.0'))
                 elif tax.amount_type == 'fixed':
                     tax_amount += tax.amount * self.quantity
        
        self.price_tax = tax_amount
        self.price_total = self.subtotal + self.price_tax
        super().save(*args, **kwargs)

    def __str__(self):
        if getattr(self, 'product_id', None):
            return f"{self.product.name} ({self.quantity})"
        return f"New Sale Order Line ({self.quantity})"

class Invoice(TenantModel):
    name = models.CharField(max_length=100, unique=True, default="New", editable=False, verbose_name="Invoice Number")
    date_invoice = models.DateTimeField(default=timezone.now)
    customer_name = models.CharField(max_length=255)
    customer_phone = models.CharField(max_length=50, blank=True, verbose_name="Customer Phone")
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Address Snapshots

    customer_address = models.TextField(blank=True, verbose_name="Shipping Address", help_text="Snapshot at time of invoice")
    billing_address = models.TextField(blank=True, verbose_name="Billing Address", help_text="Snapshot at time of invoice") # New
    origin = models.CharField(max_length=100, blank=True, null=True, help_text="Source Document (e.g. SO Name)")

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

    # Terms
    PAYMENT_TERM_CHOICES = [
        ('immediate', 'Immediate Payment'),
        ('15_days', '15 Days'),
        ('30_days', '30 Days'),
        ('45_days', '45 Days'),
        ('60_days', '2 Months'),
    ]
    payment_terms = models.CharField(max_length=20, choices=PAYMENT_TERM_CHOICES, default='immediate')
    date_due = models.DateField(null=True, blank=True, help_text="Calculated from Payment Terms")
    
    # ZATCA Localization Fields
    zatca_uuid = models.CharField(max_length=100, blank=True, null=True, verbose_name="ZATCA UUID")
    zatca_hash = models.CharField(max_length=100, blank=True, null=True, verbose_name="ZATCA XML Hash")
    zatca_previous_hash = models.CharField(max_length=100, blank=True, null=True, verbose_name="ZATCA Previous Invoice Hash")
    zatca_qr_code = models.TextField(blank=True, null=True, verbose_name="ZATCA TLV QR Code")
    zatca_status = models.CharField(max_length=50, default="draft", verbose_name="ZATCA Status")
    zatca_error_log = models.TextField(blank=True, null=True, verbose_name="ZATCA Error Log")
    zatca_xml = models.TextField(blank=True, null=True, verbose_name="ZATCA Signed XML")

    history = HistoricalRecords()
    
    def save(self, *args, **kwargs):
        if self.name == "New":
            from core.models import Sequence
            # Sequence Prefix based on Type
            seq_code = 'account.invoice'
            if self.type == 'out_refund':
                seq_code = 'account.credit_note'
                
            self.name = Sequence.next_code(seq_code)

        # Snapshot Customer Data
        if self.customer:
             if not self.customer_name: self.customer_name = self.customer.name
             if not self.customer_phone: self.customer_phone = self.customer.phone
             
             # Shipping Address Snapshot
             if not self.customer_address:
                  lines = [self.customer.address_line1, self.customer.city, self.customer.state, self.customer.postal_code, self.customer.country]
                  self.customer_address = ", ".join(filter(None, lines))
             
             # Billing Address Snapshot
             if not self.billing_address:
                  if self.customer.billing_same_as_shipping:
                       self.billing_address = self.customer_address
                  else:
                       lines = [self.customer.billing_address_line1, self.customer.billing_city, self.customer.billing_state, self.customer.billing_postal_code, self.customer.billing_country]
                       self.billing_address = ", ".join(filter(None, lines))
            
        # Calculate Due Date
        if not self.date_due and self.date_invoice:
            from datetime import timedelta
            # Ensure date_invoice is date object if it's datetime
            base_date = self.date_invoice.date() if isinstance(self.date_invoice, datetime) else self.date_invoice
            if not base_date: base_date = timezone.now().date()
            
            days = 0
            if self.payment_terms == '15_days': days = 15
            elif self.payment_terms == '30_days': days = 30
            elif self.payment_terms == '45_days': days = 45
            elif self.payment_terms == '60_days': days = 60
            
            self.date_due = base_date + timedelta(days=days)

        # Calculate Total
        
        # Calculate Total
        if self.pk:
            total = Decimal('0.0')
            for line in self.lines.all():
                line.compute_taxes()
                total += line.price_total
            self.amount_total = total
            
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        from django.core.exceptions import ValidationError
        if self.state != 'draft':
            raise ValidationError("Cannot delete posted or paid Invoice.")
        super().delete(*args, **kwargs)

    def action_invoice_post(self):
        if self.state == 'posted':
            return
            
        try:
            if not self.customer and not self.customer_name:
                raise ValueError("Customer or Customer Name is required for posting.")
    
            # 1. Identification of Accounts
            receivable_acct = self.customer.property_account_receivable if self.customer else None
            
            # Look up standard Receivable Account if customer has none
            if not receivable_acct:
                from accounts.models import Account
                receivable_acct = Account.objects.filter(account_type__type='receivable').first()
                 
            if not receivable_acct:
                raise ValueError(f"No Receivable Account found. Please ensure a global Receivable account exists.")
                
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
                name=f"DRAFT/{self.name}", # Temporary Unique Name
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
                
                # Tax Items (v10.34 M2M)
                base_amount = line.price_subtotal 
                if line.pk:
                    for tax in line.taxes.all():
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
        except ValueError:
            pass
        
        # 6. Stock Deductions (Immediate Delivery for Standalone Invoices)
        # Check if moves exist (to avoid double deduction if SO handled it)
        # If Invoice name matches SO name mechanism, we might want to check, but for now:
        # If no moves exist with this reference, we process.
        from inventory.models import StockMove, StockLocation
        from inventory.models import StockMove, StockLocation
        
        # Check if moves exist for this invoice OR its origin
        moves_exist = StockMove.objects.filter(name__startswith=self.name).exists()
        if not moves_exist and self.origin:
             moves_exist = StockMove.objects.filter(name__startswith=self.origin).exists()
             
        if not moves_exist:
            stock_loc = StockLocation.objects.filter(usage='internal').first()
            cust_loc = StockLocation.objects.filter(usage='customer').first()
            if not cust_loc: cust_loc = StockLocation.objects.create(name="Customers", usage="customer")
            
            if stock_loc:
                for line in self.lines.all():
                    if line.product.type == 'product':
                        move = StockMove.objects.create(
                            name=f"{self.name}: {line.product.name}",
                            product=line.product,
                            quantity=line.quantity,
                            uom=line.uom,
                            location=stock_loc,
                            location_dest=cust_loc,
                            state='draft', # Must be draft for process() to work
                        )
                        move.process() # Trigger Quant Update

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
        
        # Reconciliation Logic
        from accounts.models import JournalItem
        items_to_reconcile = JournalItem.objects.filter(
            entry__ref=self.name,
            account__account_type__type='receivable',
            reconciled=False
        )
        
        payment.action_post(reconcile_items=items_to_reconcile)
        
        self.state = 'paid'
        self.save()

    def __str__(self):
        return self.name

class InvoiceLine(TenantModel):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='lines')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    description = models.CharField(max_length=255, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    uom = models.ForeignKey('inventory.Uom', on_delete=models.SET_NULL, null=True, blank=True)
    price_unit = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.0'))
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Discount")
    
    # Taxes (v10.34 M2M)
    taxes = models.ManyToManyField('accounts.Tax', blank=True, verbose_name="Taxes")
    
    # v11.0: Batch tracking & Cost fields
    batch = models.ForeignKey('inventory.Batch', on_delete=models.SET_NULL, null=True, blank=True)
    batch_purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'), verbose_name="Batch Cost")
    latest_purchase_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'), verbose_name="Latest Cost")

    # Financial fields
    price_subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Subtotal (Excl. Tax)")
    price_tax = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Tax Amount")
    price_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Total (Incl. Tax)")

    def compute_taxes(self):
        """
        Compute tax amount based on selected taxes.
        """
        base_amount = (self.quantity * self.price_unit) - self.discount
        tax_amount = Decimal('0.0')
        
        # Multi-Tax Support (v10.34)
        if self.pk:
            for tax in self.taxes.all():
                if tax.type_tax_use == 'sale':
                    if tax.amount_type == 'percent':
                        if not tax.price_include:
                             tax_amount += base_amount * (tax.amount / Decimal('100.0'))
                        else:
                             base_excl = base_amount / (Decimal(1) + (tax.amount / Decimal('100.0')))
                             split_tax = base_amount - base_excl
                             tax_amount += split_tax
                             base_amount = base_excl # Cumulative reduction
                    elif tax.amount_type == 'fixed':
                        tax_amount += tax.amount * self.quantity
        
        self.price_tax = tax_amount
        self.price_subtotal = base_amount # Should be Excluded Base
        self.price_total = self.price_subtotal + self.price_tax
        self.subtotal = self.price_subtotal # Alias
        self.save()

    def clean(self):
        from django.core.exceptions import ValidationError
        if getattr(self, 'product_id', None):
            min_threshold = self.product.minimum_cost
            limit_msg = f"Minimum Cost ({min_threshold})"
            
            # Fallback to Standard Cost
            if min_threshold <= 0 and self.product.standard_price > 0:
                  min_threshold = self.product.standard_price
                  limit_msg = f"Standard Cost ({min_threshold:.2f})"

            if min_threshold > 0:
                # v10.16: Strict Base Price Enforcement
                price_to_check = self.price_unit
                if self.discount:
                     discount_per_unit = self.discount / (self.quantity if self.quantity else 1)
                     price_to_check -= discount_per_unit
                
                if price_to_check < min_threshold:
                    raise ValidationError({'price_unit': f"Price ({price_to_check:.2f}) is less than {limit_msg}"})

    def save(self, *args, **kwargs):
        if not self.uom:
            from inventory.models import Uom
            self.uom, _ = Uom.objects.get_or_create(name='Unit')
            
        if not self.price_subtotal:
             self.price_subtotal = (self.quantity * self.price_unit) - self.discount
        self.subtotal = self.price_subtotal
        super().save(*args, **kwargs)

    def __str__(self):
        if getattr(self, 'product_id', None):
            return f"{self.product.name} ({self.quantity})"
        return f"New Invoice Line ({self.quantity})"

