from django.db import models
from django.utils.translation import gettext_lazy as _
from django.conf import settings
from simple_history.models import HistoricalRecords
from core.models import TenantModel

class AccountType(TenantModel):
    name = models.CharField(max_length=50)
    code = models.CharField(max_length=20, unique=True, help_text="Internal code (e.g. 'asset', 'liability')")
    # Balance Sheet vs P&L
    TYPE_CHOICES = [
        ('asset', 'Asset'),
        ('liability', 'Liability'),
        ('equity', 'Equity'),
        ('income', 'Income'),
        ('expense', 'Expense'),
        # Granular Types for Reporting
        ('receivable', 'Account Receivable'),
        ('payable', 'Account Payable'),
        ('bank', 'Bank and Cash'),
        ('credit_card', 'Credit Card'),
    ]
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)

    def __str__(self):
        return self.name

class Account(TenantModel):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    account_type = models.ForeignKey(AccountType, on_delete=models.PROTECT)
    reconcile = models.BooleanField(default=False, help_text="Allow reconciliation/matching?")
    # Hierarchy
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='children')
    
    def __str__(self):
        return f"{self.code} - {self.name}"
    
    class Meta:
        ordering = ['code']

class Tax(TenantModel):
    name = models.CharField(max_length=50)
    type_tax_use = models.CharField(max_length=20, choices=[('sale', 'Sales'), ('purchase', 'Purchases'), ('none', 'None')], default='sale')
    
    # Tax System Scope
    TAX_SCOPE_CHOICES = [
        ('VAT', 'VAT (Value Added Tax)'),
        ('GST', 'GST (Goods and Services Tax)'),
        ('Sales Tax', 'Sales Tax'),
        ('IVA', 'IVA (Impuesto al Valor Agregado)'),
        ('MwSt', 'MwSt (Mehrwertsteuer)'),
        ('HST', 'HST (Harmonized Sales Tax)'),
        ('PST', 'PST (Provincial Sales Tax)'),
        ('JCT', 'JCT (Japanese Consumption Tax)'),
        ('ZATKA', 'ZATKA (Saudi Arabia - E-Invoicing)'),
    ]
    tax_scope = models.CharField(max_length=50, choices=TAX_SCOPE_CHOICES, null=True, blank=True, help_text="Restrict this tax to a specific tax system (e.g. ZATKA)")

    amount_type = models.CharField(max_length=20, choices=[('percent', 'Percentage'), ('fixed', 'Fixed')], default='percent')
    amount = models.DecimalField(max_digits=10, decimal_places=4, default=0.0)
    price_include = models.BooleanField(default=False, help_text="Is Tax included in Price?")
    
    # Accounting link
    account = models.ForeignKey(Account, on_delete=models.SET_NULL, null=True, blank=True, help_text="Account to post Tax to (e.g. GST Payable)")
    
    # Grouping (Simple version: Parent Tax or Tag)
    # For now, let's keep it simple. Complex Grouping (Tax of Tax) can be added if needed.
    
    def __str__(self):
        return f"{self.name} ({self.amount} {'%' if self.amount_type == 'percent' else ''})"

class Journal(TenantModel):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=10, unique=True)
    type = models.CharField(max_length=20, choices=[
        ('sale', 'Sales'),
        ('purchase', 'Purchase'),
        ('cash', 'Cash'),
        ('bank', 'Bank'),
        ('general', 'Miscellaneous'),
    ])
    default_debit_account = models.ForeignKey(Account, on_delete=models.SET_NULL, null=True, blank=True, related_name='journals_debit')
    default_credit_account = models.ForeignKey(Account, on_delete=models.SET_NULL, null=True, blank=True, related_name='journals_credit')

    def __str__(self):
        return f"{self.name} ({self.code})"

class JournalEntry(TenantModel):
    name = models.CharField(max_length=100, unique=True, default='/', editable=False) # Sequence
    date = models.DateField()
    journal = models.ForeignKey(Journal, on_delete=models.PROTECT)
    ref = models.CharField(max_length=100, blank=True, help_text="External Reference (e.g. Invoice #)")
    state = models.CharField(max_length=20, choices=[('draft', 'Draft'), ('posted', 'Posted')], default='draft')
    
    def save(self, *args, **kwargs):
        if (self.name == '/' or self.name.startswith('DRAFT/')) and self.state == 'posted':
            # Generate Sequence based on Journal code
            from core.models import Sequence
            # Sequence Code convention: 'journal.CODE' (e.g. journal.sales, journal.stk)
            seq_code = f"journal.{self.journal.code.lower()}"
            
            # Ensure sequence exists
            if not Sequence.objects.filter(code=seq_code).exists():
                 Sequence.objects.create(
                     code=seq_code, 
                     name=f"{self.journal.name} Sequence", 
                     prefix=f"{self.journal.code}/%%(year)s/"
                 )
            
            self.name = Sequence.next_code(seq_code, date_ref=self.date)
        
        # --- Backdating Control ---
        from core.models import CompanyConfiguration
        from django.core.exceptions import ValidationError
        
        config = CompanyConfiguration.get_solo()
        if config.fiscal_lock_date and self.date <= config.fiscal_lock_date:
            raise ValidationError(f"Cannot add/modify entry dated {self.date} which is before Lock Date {config.fiscal_lock_date}.")
            
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        from django.core.exceptions import ValidationError
        if self.state == 'posted':
            raise ValidationError("Cannot delete Posted Journal Entry. Use Reversal.")
        super().delete(*args, **kwargs)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "Journal Entries"
        ordering = ['-date', '-name']

    history = HistoricalRecords()

class JournalItem(TenantModel):
    entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name='items')
    account = models.ForeignKey(Account, on_delete=models.PROTECT)
    label = models.CharField(max_length=200, blank=True)
    debit = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    credit = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    
    # Partner link is crucial for AP/AR
    partner = models.ForeignKey('sales.Customer', on_delete=models.SET_NULL, null=True, blank=True)
    vendor = models.ForeignKey('purchase.Vendor', on_delete=models.SET_NULL, null=True, blank=True)
    
    # For reconciliation later
    reconciled = models.BooleanField(default=False)
    amount_residual = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, help_text="Amount still due")

    def save(self, *args, **kwargs):
        if not self.pk and self.account.account_type.type in ['receivable', 'payable']:
            if self.debit > 0:
                self.amount_residual = self.debit
            elif self.credit > 0:
                self.amount_residual = self.credit
        super().save(*args, **kwargs)

    def reconcile_with(self, other_item):
        """
        Match this item with another (e.g. Payment with Invoice).
        Updates amount_residual and reconciled fields.
        """
        if self.account != other_item.account:
            raise ValueError("Items must belong to the same account to reconcile.")
            
        # Determine how much can be reconciled
        # (Min of both residuals)
        amount_to_reconcile = min(self.amount_residual, other_item.amount_residual)
        
        if amount_to_reconcile <= 0:
            return
            
        self.amount_residual -= amount_to_reconcile
        if self.amount_residual <= 0:
            self.reconciled = True
        self.save()
        
        other_item.amount_residual -= amount_to_reconcile
        if other_item.amount_residual <= 0:
            other_item.reconciled = True
        other_item.save()

    def __str__(self):
        return f"{self.account.code}: {self.debit or self.credit}"

    history = HistoricalRecords()

