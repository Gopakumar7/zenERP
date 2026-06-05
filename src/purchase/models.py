from django.db import models
from inventory.models import Product, StockLocation, Uom, StockMove, StockQuant
from django.utils import timezone
from decimal import Decimal
from simple_history.models import HistoricalRecords
from core.models import TenantModel

def get_default_purchase_tax():
    try:
        from django.db import connection
        from core.models import CompanyConfiguration
        if 'core_companyconfiguration' not in connection.introspection.table_names():
            return None
        config = CompanyConfiguration.get_solo()
        return config.default_purchase_tax_id
    except Exception:
        return None

def _get_default_vendor_payable_account():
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

def _get_default_vendor_receivable_account():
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

class Vendor(TenantModel):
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
    property_account_payable = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, related_name='vendor_payable_set', help_text="Account for Vendor Debt (Payable)", default=_get_default_vendor_payable_account)
    property_account_receivable = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, related_name='vendor_receivable_set', help_text="Account for Vendor Refunds", default=_get_default_vendor_receivable_account)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.vendor_code:
             from core.models import Sequence
             self.vendor_code = Sequence.next_code('purchase.vendor')
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

class PurchaseOrder(TenantModel):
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
    history = HistoricalRecords()
    
    def save(self, *args, **kwargs):
        # 1. Recalculate Total if PK exists (Lines exist)
        if self.pk:
            # Aggregate or loop? Loop is safer for computed fields on lines
            # But line.save() calls order.save(), infinite recursion risk!
            # Pattern: Line saves -> Updates self -> updates Order Total -> Order Save (without lines loop)
            # OR: Order Save -> Loops lines -> Updates total. 
            # Better: Order Save calculates total.
            
            # Simple Sum
            # Patterns: Calculate from lines price_total
            total = sum(line.price_total for line in self.lines.all())
            self.amount_total = total
            
        if self.name == "New":
            from core.models import Sequence
            self.name = Sequence.next_code('purchase.order')
            
        # Trigger Accounting Entry on Confirmation
        if self.pk:
            old_instance = PurchaseOrder.objects.get(pk=self.pk)
            if old_instance.state != 'purchase' and self.state == 'purchase':
                self._create_accounting_entry()
                
        super().save(*args, **kwargs)

    def _create_accounting_entry(self):
        """
        Create Journal Entry when PO is confirmed.
        Dr Inventory/Expense
        Cr Payable
        """
        from accounts.models import Journal, JournalEntry, JournalItem
        
        # Prevent duplicates
        if JournalEntry.objects.filter(ref=self.name).exists():
            return

        journal = Journal.objects.filter(type='purchase').first()
        if not journal:
            return # Silent fail or log
            
        payable_acct = self.vendor.property_account_payable
        if not payable_acct:
            return

        entry = JournalEntry.objects.create(
            date=self.date_order,
            journal=journal,
            ref=self.name,
            name=f"DRAFT/PO/{self.name}",
            state='draft'
        )
        
        total_val = Decimal('0.0')
        for line in self.lines.all():
            acct = line.product.property_account_stock if line.product.type == 'product' else line.product.property_account_expense
            if not acct:
                acct = line.product.property_account_expense # Fallback
            
            if acct:
                JournalItem.objects.create(
                    entry=entry,
                    account=acct,
                    label=f"{self.name} - {line.product.name}",
                    debit=line.price_total,
                    credit=0,
                    vendor=self.vendor # Correctly link vendor
                )
                total_val += line.price_total
                
        if total_val > 0:
            # Credit Payable
            JournalItem.objects.create(
                entry=entry,
                account=payable_acct,
                label=f"{self.name} - Payable",
                credit=total_val,
                debit=0,
                vendor=self.vendor
            )
            entry.state = 'posted'
            entry.save()
    def __str__(self):
        return self.name

    def register_payment(self, payment_method_code='cash'):
        """
        Quick Payment Registration for Confirmed PO.
        """
        if self.state != 'purchase':
             raise ValueError("Order must be Confirmed (Purchase Order) to register payment.")
        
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
        
        # Reconciliation Logic
        from accounts.models import JournalItem
        items_to_reconcile = JournalItem.objects.filter(
            entry__ref=self.name,
            account__account_type__type='payable',
            reconciled=False
        )
        
        payment.action_post(reconcile_items=items_to_reconcile)
        
        self.state = 'done' # standard PO state after full pay/receive is 'done'
        self.save()

class PurchaseOrderLine(TenantModel):
    order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='lines')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    description = models.CharField(max_length=255, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    uom = models.ForeignKey(Uom, on_delete=models.SET_NULL, null=True, blank=True)
    price_unit = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.0'))
    taxes = models.ManyToManyField('accounts.Tax', blank=True, verbose_name="Taxes")
    
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Subtotal (Excl. Tax)")
    price_tax = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Tax Amount")
    price_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Total (Incl. Tax)")

    def calculate_total(self):
        """
        Compute tax amount based on selected taxes.
        """
        base_amount = self.quantity * self.price_unit
        tax_amount = Decimal('0.0')
        
        # Multi-Tax Support (v10.34)
        if self.pk:
            for tax in self.taxes.all():
                if tax.amount_type == 'percent':
                    if not tax.price_include:
                         tax_amount += base_amount * (tax.amount / Decimal('100.0'))
                    else:
                         base_excl = base_amount / (Decimal(1) + (tax.amount / Decimal('100.0')))
                         split_tax = base_amount - base_excl
                         tax_amount += split_tax
                         base_amount = base_excl
                elif tax.amount_type == 'fixed':
                    tax_amount += tax.amount * self.quantity
        
        self.price_tax = tax_amount
        self.subtotal = base_amount 
        self.price_total = self.subtotal + self.price_tax

    def save(self, *args, **kwargs):
        if not self.uom:
            from inventory.models import Uom
            self.uom, _ = Uom.objects.get_or_create(name='Unit')
            
        # Auto-fill Price from Product Cost if 0
        if self.price_unit == 0 and self.product:
            self.price_unit = self.product.standard_price
            
        self.calculate_total()
        super().save(*args, **kwargs)
        
        # Trigger Parent Update
        self.order.save()

class GoodsReceipt(TenantModel):
    name = models.CharField(max_length=100, unique=True, default="New", editable=False)
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name='receipts')
    date_done = models.DateTimeField(auto_now_add=True)
    
    STATE_CHOICES = [
        ('draft', 'Draft'),
        ('done', 'Done'),
    ]
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default='draft')
    
    def generate_moves(self):
        """Generates draft StockMoves for this receipt (Incoming)."""
        if self.state != 'draft':
            return
            
        # Get/Create Vendor Location
        vendor_loc, _ = StockLocation.objects.get_or_create(name="Vendors", defaults={'usage': 'supplier'})
        
        # Get Main Warehouse (Internal)
        warehouse = StockLocation.objects.filter(usage='internal').first()
        if not warehouse:
            warehouse = StockLocation.objects.create(name="Main Warehouse", usage="internal")
            
        # Check if moves exist to avoid duplicates
        # using name convention "GRN {name}"
        if StockMove.objects.filter(name=f"GRN {self.name}").exists():
            return

        for line in self.purchase_order.lines.all():
            # v11.0: Create/Identify Batch for this receipt
            from inventory.models import Batch
            batch_name = f"{self.purchase_order.name}/{line.product.id}"
            batch, _ = Batch.objects.get_or_create(
                product=line.product,
                name=batch_name,
                defaults={'purchase_cost': line.price_unit}
            )

            StockMove.objects.create(
                name=f"GRN {self.name}",
                product=line.product,
                batch=batch, # Link Batch
                quantity=line.quantity,
                uom=line.uom,
                location=vendor_loc,    # Source: Vendor
                location_dest=warehouse,# Dest: Warehouse
                state='draft' # Incoming (Reserved/Expected)
            )

    def process_receipt(self):
        """Moves stock from Vendor Location to Main Warehouse"""
        if self.state == 'done': 
            return
            
        # Ensure moves exist
        self.generate_moves()
        
        # Process existing draft moves
        moves = StockMove.objects.filter(name=f"GRN {self.name}", state='draft')
        for move in moves:
            move.process()
            
        # --- Update Product Purchase Price & Supplier Info (v9.0 Requested Feature) ---
        from inventory.models import ProductSupplierInfo
        for line in self.purchase_order.lines.all():
            if line.product.standard_price != line.price_unit:
                line.product.standard_price = line.price_unit
                line.product.save(update_fields=['standard_price'])
                
            # Update precise Vendor + UoM pricing
            ProductSupplierInfo.objects.update_or_create(
                product=line.product,
                vendor=self.purchase_order.vendor,
                uom=line.uom,
                defaults={'price': line.price_unit}
            )

        # --- Accounting Post (Stock Valuation) ---
        from accounts.models import Journal, JournalEntry, JournalItem
        
        # Find Stock Journal
        journal = Journal.objects.filter(code='STK').first()
        if not journal:
             journal = Journal.objects.filter(type='general').first()
             
        if journal:
             # Calculate total value to see if we need an entry
             # We iterate confirmed moves
             done_moves = StockMove.objects.filter(name=f"GRN {self.name}", state='done')
             
             has_lines = False
             entry = JournalEntry.objects.create(
                 date=self.date_done,
                 journal=journal,
                 ref=f"{self.name} - Stock Valuation",
                 name=f"DRAFT/STK/{self.name}", # Temporary Unique Name
                 state='draft'
             )
             
             for move in done_moves:
                 product = move.product
                 # Valuation: Cost * Qty
                 value = move.quantity * product.standard_price
                 
                 if value == 0: continue
                 
                 # Accounts
                 acc_stock = product.property_account_stock
                 acc_input = product.property_account_stock_in
                 
                 if acc_stock and acc_input:
                     # DR Stock (Asset)
                     JournalItem.objects.create(
                         entry=entry,
                         account=acc_stock,
                         label=f"{product.name} (Qty: {move.quantity})",
                         debit=value,
                         credit=0
                     )
                     # CR Stock Input (Interim Liability)
                     JournalItem.objects.create(
                         entry=entry,
                         account=acc_input,
                         label=f"{product.name} (Grn In)",
                         credit=value,
                         debit=0
                     )
                     has_lines = True
            
             if has_lines:
                 entry.state = 'posted'
                 entry.save()
             else:
                 entry.delete()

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

class VendorBill(TenantModel):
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
    history = HistoricalRecords()
    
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
            
        try:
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
                name=f"DRAFT/{self.name}", # Temporary Unique Name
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
                vendor=self.vendor
            )
            
            entry.state = 'posted'
            entry.save()
        except ValueError:
            pass
        
        if not self.purchase_order:
             # Default behavior for Vendor Bill is purely accounting.
             # Stock provided by GRN unless this is some edge case.
             # Reverting standalone stock logic as requested to separate concerns.
             pass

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
        
        # Reconciliation Logic: Find the payable item of this bill
        from accounts.models import JournalItem
        items_to_reconcile = JournalItem.objects.filter(
            entry__ref__icontains=self.name,
            account__account_type__type='payable',
            reconciled=False
        )
        
        payment.action_post(reconcile_items=items_to_reconcile)
        
        self.state = 'paid'
        self.save()

    def __str__(self):
        return f"{self.name} ({self.vendor.name if self.vendor else 'No Vendor'})"

    class Meta:
        verbose_name = "Vendor Bill"
        verbose_name_plural = "Vendor Bills"

class VendorBillLine(TenantModel):
    bill = models.ForeignKey(VendorBill, on_delete=models.CASCADE, related_name='lines')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    description = models.CharField(max_length=255, blank=True)
    quantity = models.PositiveIntegerField(default=1)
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
        
        if self.pk:
            for tax in self.taxes.all():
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
        if not self.uom:
            from inventory.models import Uom
            self.uom, _ = Uom.objects.get_or_create(name='Unit')
            
        if not self.price_subtotal:
             self.price_subtotal = self.quantity * self.price_unit
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.product.name}"

class PurchaseRequest(TenantModel):
    name = models.CharField(max_length=100, unique=True, default="New", editable=False)
    vendor = models.ForeignKey(Vendor, on_delete=models.CASCADE)
    date_request = models.DateTimeField(default=timezone.now)
    vendor_reference = models.CharField(max_length=100, blank=True)
    
    STATE_CHOICES = [
        ('draft', 'Draft'),
        ('posted', 'Posted'),
        ('paid', 'Paid'),
    ]
    state = models.CharField(max_length=20, choices=STATE_CHOICES, default='draft')
    amount_total = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    
    history = HistoricalRecords()

    def save(self, *args, **kwargs):
        if self.name == "New":
            from django.utils import timezone
            year = timezone.now().year
            count = PurchaseRequest.objects.count() + 1
            self.name = f"PREQ/{year}/{str(count).zfill(4)}"
            
        # Re-calculate total if lines exist (even for new objects if lines were added before first save, 
        # though usually lines are added after PR creation)
        if self.pk:
            total = Decimal('0.0')
            for line in self.lines.all():
                line.calculate_total()
                total += line.price_total
            self.amount_total = total
            
        super().save(*args, **kwargs)

    def action_post(self):
        if self.state == 'posted': return
        
        # 1. --- Accounting Entry ---
        try:
            if not self.vendor: raise ValueError("Vendor required.")
            payable_acct = self.vendor.property_account_payable
            if not payable_acct: raise ValueError("Vendor has no Payable Account.")
            
            from accounts.models import Journal, JournalEntry, JournalItem
            journal = Journal.objects.filter(type='purchase').first()
            if not journal: raise ValueError("No Purchase Journal.")
            
            # Handle retry: Delete existing draft entry if present
            # This prevents constraint errors if a previous attempt failed
            # Handle retry: Check if entry already exists by Reference
            existing_ref = self.name
            if self.vendor_reference:
                existing_ref = f"{self.name} {self.vendor_reference}"
                
            existing_entry = JournalEntry.objects.filter(ref=existing_ref).first()
            if not existing_entry:
                # Fallback check for old style reference if it migrated
                existing_entry = JournalEntry.objects.filter(ref=f"{self.name} ").first()
            
            if existing_entry:
                if existing_entry.state == 'posted':
                    # Already posted. Assume success for this part.
                    # If we return here, we might skip stock moves if they weren't done?
                    # Ideally we should just use this entry and proceed.
                    entry = existing_entry
                    # Skip creation steps
                else:
                    # Draft collision? Delete and recreate
                    existing_entry.delete()
                    entry = None
            else:
                entry = None
    
            if not entry:
                entry = JournalEntry.objects.create(
                    date=self.date_request,
                    journal=journal,
                    ref=existing_ref,
                    name=f"DRAFT/{self.name}",
                    state='draft'
                )
                
                total_credit = Decimal('0.0')
                
                for line in self.lines.all():
                     product = line.product
                     acct = product.property_account_stock if product.type == 'product' else product.property_account_expense
                     if not acct: acct = product.property_account_expense # Fallback
                     if not acct: raise ValueError(f"No Account for {product.name}")
                     
                     # Split Tax from Base (v10.15)
                     JournalItem.objects.create(
                         entry=entry,
                         account=acct,
                         label=f"{self.name} - {product.name} (Base)",
                         debit=line.price_subtotal,
                         credit=0,
                         vendor=self.vendor
                     )
                     total_credit += line.price_subtotal

                     # Multiple Taxes (v10.34 M2M)
                     if line.pk:
                         for tax in line.taxes.all():
                             if tax.account:
                                 this_tax_amt = Decimal('0.0')
                                 if tax.amount_type == 'percent':
                                      this_tax_amt = line.price_subtotal * (tax.amount / Decimal('100.0'))
                                 else:
                                      this_tax_amt = tax.amount * line.quantity
                                      
                                 JournalItem.objects.create(
                                     entry=entry,
                                     account=tax.account,
                                     label=f"{self.name} - {tax.name}",
                                     debit=this_tax_amt,
                                     credit=0,
                                     vendor=self.vendor
                                 )
                                 total_credit += this_tax_amt
                     
                # Credit Payable
                JournalItem.objects.create(
                    entry=entry,
                    account=payable_acct,
                    label=f"{self.name} - Payable",
                    credit=total_credit,
                    debit=0,
                    vendor=self.vendor
                )
                
                entry.state = 'posted'
            entry.save()
        except ValueError as e:
            # Re-raise or handle properly instead of silent pass
            raise ValueError(f"Accounting Error: {str(e)}")
        
        # 2. --- Stock Moves ---
        from inventory.models import StockMove, StockLocation
        vendor_loc, _ = StockLocation.objects.get_or_create(name="Vendors", defaults={'usage': 'supplier'})
        internal_loc = StockLocation.objects.filter(usage='internal').first()
        if not internal_loc: internal_loc = StockLocation.objects.create(name="Main Warehouse", usage="internal")
        
        for line in self.lines.all():
            if line.product.type == 'product':
                # v11.0: Create Batch
                from inventory.models import Batch
                batch_name = f"{self.name}/{line.product.id}"
                batch, _ = Batch.objects.get_or_create(
                    product=line.product,
                    name=batch_name,
                    defaults={'purchase_cost': line.price_unit}
                )

                move = StockMove.objects.create(
                    name=f"{self.name}: {line.product.name}",
                    product=line.product,
                    batch=batch, # Link Batch
                    quantity=line.quantity,
                    uom=line.uom,
                    location=vendor_loc,
                    location_dest=internal_loc,
                    state='draft'
                )
                move.process()
                
            # --- Update Product Purchase Price & Supplier Info (v9.0 Requested Feature) ---
            if line.product.standard_price != line.price_unit:
                line.product.standard_price = line.price_unit
                line.product.save(update_fields=['standard_price'])
                
            # Update precise Vendor + UoM pricing
            from inventory.models import ProductSupplierInfo
            ProductSupplierInfo.objects.update_or_create(
                product=line.product,
                vendor=self.vendor,
                uom=line.uom,
                defaults={'price': line.price_unit}
            )
        
        self.state = 'posted'
        self.save()

    def register_payment(self, method_code='cash'):
        if self.state != 'posted': raise ValueError("Must be Posted.")
        from finance.models import Payment, PaymentMethod
        method = PaymentMethod.objects.filter(code=method_code).first()
        if not method: method = PaymentMethod.objects.first()
        
        pay = Payment.objects.create(
            date=timezone.now().date(),
            amount=self.amount_total,
            payment_method=method,
            vendor=self.vendor,
            payment_type='outbound',
            ref=f"Payment for {self.name}",
            state='draft'
        )
        
        # Reconciliation Logic
        from accounts.models import JournalItem
        items_to_reconcile = JournalItem.objects.filter(
            entry__ref__icontains=self.name,
            account__account_type__type='payable',
            reconciled=False
        )
        
        pay.action_post(reconcile_items=items_to_reconcile)
        
        self.state = 'paid'
        self.save()

    def __str__(self):
        return f"{self.name}"

class PurchaseRequestLine(models.Model):
    request = models.ForeignKey(PurchaseRequest, on_delete=models.CASCADE, related_name='lines')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    description = models.CharField(max_length=255, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    uom = models.ForeignKey(Uom, on_delete=models.SET_NULL, null=True, blank=True)
    price_unit = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.0'))
    taxes = models.ManyToManyField('accounts.Tax', blank=True, verbose_name="Taxes")
    
    price_subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Subtotal (Excl. Tax)")
    price_tax = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Tax Amount")
    price_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.0'), verbose_name="Total (Incl. Tax)")

    def calculate_total(self):
        """
        Compute tax amount based on selected taxes.
        """
        base_amount = self.quantity * self.price_unit
        tax_amount = Decimal('0.0')
        
        # Multi-Tax Support (v10.34)
        if self.pk:
            for tax in self.taxes.all():
                if tax.amount_type == 'percent':
                    if not tax.price_include:
                         tax_amount += base_amount * (tax.amount / Decimal('100.0'))
                    else:
                         base_excl = base_amount / (Decimal(1) + (tax.amount / Decimal('100.0')))
                         split_tax = base_amount - base_excl
                         tax_amount += split_tax
                         base_amount = base_excl
                elif tax.amount_type == 'fixed':
                    tax_amount += tax.amount * self.quantity
        
        self.price_tax = tax_amount
        self.price_subtotal = base_amount 
        self.price_total = self.price_subtotal + self.price_tax

    def save(self, *args, **kwargs):
        if not self.uom:
            from inventory.models import Uom
            self.uom, _ = Uom.objects.get_or_create(name='Unit')
            
        self.calculate_total()
        super().save(*args, **kwargs)
        
        # Trigger parent re-calculation
        if self.request:
            self.request.save()

