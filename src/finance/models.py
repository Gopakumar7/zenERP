from django.db import models
from django.utils.translation import gettext_lazy as _
from core.models import TenantModel

class PaymentMethod(TenantModel):
    name = models.CharField(max_length=50)
    code = models.CharField(max_length=20, unique=True, default='cash')
    type = models.CharField(max_length=20, choices=[('cash', 'Cash'), ('bank', 'Bank')])
    
    # Link to an account (Where money moves TO/FROM)
    account = models.ForeignKey('accounts.Account', on_delete=models.PROTECT, help_text="e.g. Cash Account or Bank Account")
    
    def __str__(self):
        return self.name

class Payment(TenantModel):
    name = models.CharField(max_length=100, unique=True, default="New", editable=False)
    date = models.DateField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.ForeignKey(PaymentMethod, on_delete=models.PROTECT)
    partner = models.ForeignKey('sales.Customer', on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Customer")
    vendor = models.ForeignKey('purchase.Vendor', on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Vendor")
    ref = models.CharField(max_length=100, blank=True, help_text="Memo/Cheque No")
    
    PAYMENT_TYPE_CHOICES = [
        ('inbound', 'Receive Money'),
        ('outbound', 'Send Money'),
    ]
    payment_type = models.CharField(max_length=20, choices=PAYMENT_TYPE_CHOICES, default='inbound')
    
    state = models.CharField(max_length=20, choices=[('draft', 'Draft'), ('posted', 'Posted')], default='draft')

    # Link to Journal Entry
    journal_entry = models.OneToOneField('accounts.JournalEntry', on_delete=models.SET_NULL, null=True, blank=True)

    def save(self, *args, **kwargs):
        if self.name == "New":
            from django.utils import timezone
            year = self.date.year
            count = Payment.objects.filter(date__year=year).count() + 1
            prefix = "PAY/IN" if self.payment_type == 'inbound' else "PAY/OUT"
            self.name = f"{prefix}/{year}/{str(count).zfill(4)}"
        super().save(*args, **kwargs)

    def action_post(self, reconcile_items=None):
        if self.state == 'posted':
            return
            
        from accounts.models import Journal, JournalEntry, JournalItem
        
        try:
            # 1. Determine Accounts
            # Liquidity Account (Bank/Cash)
            liquidity_acct = self.payment_method.account
            if not liquidity_acct:
                 raise ValueError(f"Payment Method {self.payment_method.name} has no Account.")
                 
            # Counterpart Account (Receivable/Payable)
            counterpart_acct = None
            partner_obj = None
            
            if self.payment_type == 'inbound':
                # Receiving Money -> Credit Receivable
                if not self.partner:
                    raise ValueError("Customer is required for Inbound payments.")
                counterpart_acct = self.partner.property_account_receivable
                if not counterpart_acct:
                    raise ValueError(f"Customer {self.partner.name} has no Receivable Account.")
                partner_obj = self.partner
                
            elif self.payment_type == 'outbound':
                # Sending Money -> Debit Payable
                if not self.vendor:
                    raise ValueError("Vendor is required for Outbound payments.")
                counterpart_acct = self.vendor.property_account_payable
                if not counterpart_acct:
                    raise ValueError(f"Vendor {self.vendor.name} has no Payable Account.")
                # Standardizing partner object might be tricky if models differ, 
                # for now JournalItem partner is usually Customer. 
                # We'll leave partner=None for Vendor or need GenericFK.
                pass
                
            # 2. Find Journal
            # Use Bank or Cash journal?
            # PaymentMethod should ideally link to a Journal, OR we find by type.
            # Let's try to find a journal that matches the PaymentMethod type.
            j_type = self.payment_method.type # 'cash' or 'bank'
            journal = Journal.objects.filter(type=j_type).first()
            if not journal:
                 # Fallback
                 journal = Journal.objects.filter(type='general').first()
            
            if not journal:
                 raise ValueError(f"No Journal found for type '{j_type}'.")
    
            # 3. Create Entry
            entry = JournalEntry.objects.create(
                date=self.date,
                journal=journal,
                ref=f"{self.name} {self.ref}",
                name=f"DRAFT/{self.name}", # Temporary Unique Name
                state='draft'
            )
            
            # 4. Create Items
            # Inbound: Dr Bank (Liquidity), Cr Receivable (Counterpart)
            # Outbound: Dr Payable (Counterpart), Cr Bank (Liquidity)
            
            p_item = None
            if self.payment_type == 'inbound':
                # Dr Bank
                JournalItem.objects.create(
                    entry=entry,
                    account=liquidity_acct,
                    label=f"{self.name} (Receipt)",
                    debit=self.amount,
                    credit=0
                )
                # Cr Receivable
                p_item = JournalItem.objects.create(
                    entry=entry,
                    account=counterpart_acct,
                    label=f"Payment from {self.partner.name}",
                    credit=self.amount,
                    debit=0,
                    partner=partner_obj
                )
            else:
                # Dr Payable
                p_item = JournalItem.objects.create(
                    entry=entry,
                    account=counterpart_acct,
                    label=f"Payment to {self.vendor.name}",
                    debit=self.amount,
                    credit=0
                )
                # Cr Bank
                JournalItem.objects.create(
                    entry=entry,
                    account=liquidity_acct,
                    label=f"{self.name} (Payment)",
                    credit=self.amount,
                    debit=0
                )
                
            entry.state = 'posted'
            entry.save()
            
            self.journal_entry = entry
            
            # 5. Reconciliation
            if p_item and reconcile_items:
                for item in reconcile_items:
                    p_item.reconcile_with(item)
                    
        except ValueError:
            pass
        self.state = 'posted'
        self.save()

    def delete(self, *args, **kwargs):
        from django.core.exceptions import ValidationError
        if self.state != 'draft':
            raise ValidationError("Cannot delete Posted Payment.")
        super().delete(*args, **kwargs)

    def __str__(self):
         return f"{self.name} - {self.amount}"
