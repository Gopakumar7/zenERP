from django.db import models
from django.utils.translation import gettext_lazy as _
from django.conf import settings

class AccountType(models.Model):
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

class Account(models.Model):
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

class Tax(models.Model):
    name = models.CharField(max_length=50)
    type_tax_use = models.CharField(max_length=20, choices=[('sale', 'Sales'), ('purchase', 'Purchases'), ('none', 'None')], default='sale')
    amount_type = models.CharField(max_length=20, choices=[('percent', 'Percentage'), ('fixed', 'Fixed')], default='percent')
    amount = models.DecimalField(max_digits=10, decimal_places=4, default=0.0)
    price_include = models.BooleanField(default=False, help_text="Is Tax included in Price?")
    
    # Accounting link
    account = models.ForeignKey(Account, on_delete=models.SET_NULL, null=True, blank=True, help_text="Account to post Tax to (e.g. GST Payable)")
    
    # Grouping (Simple version: Parent Tax or Tag)
    # For now, let's keep it simple. Complex Grouping (Tax of Tax) can be added if needed.
    
    def __str__(self):
        return f"{self.name} ({self.amount} {'%' if self.amount_type == 'percent' else ''})"

class Journal(models.Model):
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

class JournalEntry(models.Model):
    name = models.CharField(max_length=100, unique=True, default='/', editable=False) # Sequence
    date = models.DateField()
    journal = models.ForeignKey(Journal, on_delete=models.PROTECT)
    ref = models.CharField(max_length=100, blank=True, help_text="External Reference (e.g. Invoice #)")
    state = models.CharField(max_length=20, choices=[('draft', 'Draft'), ('posted', 'Posted')], default='draft')
    
    def save(self, *args, **kwargs):
        if self.name == '/' and self.state == 'posted':
            # Generate Sequence based on Journal code
            # Simplified for now
            from django.utils import timezone
            year = self.date.year
            count = JournalEntry.objects.filter(journal=self.journal, date__year=year).count() + 1
            self.name = f"{self.journal.code}/{year}/{str(count).zfill(4)}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "Journal Entries"
        ordering = ['-date', '-name']

class JournalItem(models.Model):
    entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name='items')
    account = models.ForeignKey(Account, on_delete=models.PROTECT)
    label = models.CharField(max_length=200, blank=True)
    debit = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    credit = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    
    # Partner/Customer link is crucial for AP/AR
    partner = models.ForeignKey('sales.Customer', on_delete=models.SET_NULL, null=True, blank=True)
    
    # For reconciliation later
    reconciled = models.BooleanField(default=False)
    amount_residual = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, help_text="Amount still due")

    def __str__(self):
        return f"{self.account.code}: {self.debit or self.credit}"

