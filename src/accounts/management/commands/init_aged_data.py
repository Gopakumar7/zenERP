from django.core.management.base import BaseCommand
from accounts.models import Account, Journal, JournalEntry, JournalItem
from sales.models import Customer
from django.utils import timezone
from datetime import timedelta
import random

class Command(BaseCommand):
    help = 'Initialize Aged Test Data for Reports'

    def handle(self, *args, **kwargs):
        self.stdout.write("Initializing Aged Data...")

        # 1. Get/Create Partners
        partners = []
        for name in ['Local Shop', 'Big Corp', 'Parts Ltd', 'Office Supply Co']:
            p, _ = Customer.objects.get_or_create(name=name)
            partners.append(p)

        # 2. Get Accounts
        acct_ar = Account.objects.filter(account_type__type='receivable').first()
        acct_ap = Account.objects.filter(account_type__type='payable').first()
        acct_sales = Account.objects.filter(account_type__type='income').first()
        acct_exp = Account.objects.filter(account_type__type='expense').first()

        if not (acct_ar and acct_ap and acct_sales and acct_exp):
            self.stdout.write(self.style.ERROR("Missing basic accounts. Run 'init_accounts' first."))
            return

        # 3. Get Journals
        journal_inv = Journal.objects.filter(type='sale').first()
        journal_bill = Journal.objects.filter(type='purchase').first()

        # 4. Create Transactions
        # Scenarios:
        # A. Recent (Green) - < 5 Days
        # B. Warning (Yellow) - 5-10 Days
        # C. Overdue (Red) - > 10 Days
        
        scenarios = [
            (0, 'INV-RECENT', journal_inv, acct_ar, acct_sales, 1000),
            (2, 'INV-RECENT-2', journal_inv, acct_ar, acct_sales, 500),
            (6, 'INV-WARN-1', journal_inv, acct_ar, acct_sales, 2000),
            (8, 'INV-WARN-2', journal_inv, acct_ar, acct_sales, 1500),
            (15, 'INV-LATE-1', journal_inv, acct_ar, acct_sales, 5000),
            (30, 'INV-LATE-2', journal_inv, acct_ar, acct_sales, 3000),
            # Payables
            (6, 'BILL-WARN-1', journal_bill, acct_ap, acct_exp, 1200),
            (20, 'BILL-LATE-1', journal_bill, acct_ap, acct_exp, 400),
        ]

        today = timezone.now().date()

        for days_ago, ref, journal, main_acct, target_acct, amount in scenarios:
            date_val = today - timedelta(days=days_ago)
            
            # Check if exists
            if JournalEntry.objects.filter(ref=ref).exists():
                continue
                
            entry = JournalEntry.objects.create(
                date=date_val,
                journal=journal,
                ref=ref,
                state='posted'
            )
            
            customer = random.choice(partners)
            
            # Main Line (AR/AP)
            # For AR: Debit
            # For AP: Credit
            debit = amount if journal.type == 'sale' else 0
            credit = amount if journal.type == 'purchase' else 0
            
            JournalItem.objects.create(
                entry=entry,
                account=main_acct,
                label=f"Aged Item {days_ago} days",
                debit=debit,
                credit=credit,
                partner=customer,
                amount_residual=amount, # Full amount pending
                reconciled=False
            )
            
            # Counterpart (Income/Expense)
            # Reverse of Main
            JournalItem.objects.create(
                entry=entry,
                account=target_acct,
                label="Target",
                debit=credit,
                credit=debit,
                # No amount_residual for P&L items technically
            )
            
            self.stdout.write(f"Created {ref} dated {date_val}")

        self.stdout.write(self.style.SUCCESS("Successfully seeded aged data."))
