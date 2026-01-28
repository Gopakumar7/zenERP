from django.core.management.base import BaseCommand
from accounts.models import AccountType, Account, Journal, JournalEntry, JournalItem
from django.utils import timezone
import random
from datetime import timedelta, date

class Command(BaseCommand):
    help = 'Initialize Basic Accounts and Test Data'

    def handle(self, *args, **kwargs):
        self.stdout.write("Initializing Accounts...")

        # 1. Account Types
        types = {
            'asset': 'Asset',
            'liability': 'Liability',
            'equity': 'Equity',
            'income': 'Income',
            'expense': 'Expense',
            'receivable': 'Account Receivable',
            'payable': 'Account Payable',
            'bank': 'Bank and Cash',
            'credit_card': 'Credit Card',
        }
        
        type_objs = {}
        for code, name in types.items():
            obj, created = AccountType.objects.get_or_create(code=code, defaults={'name': name, 'type': code})
            type_objs[code] = obj

        # 2. Basic Accounts
        accounts_data = [
            # Code, Name, Type Code, Reconcile
            ('101000', 'Main Bank', 'bank', True),
            ('101001', 'Petty Cash', 'bank', True),
            ('120000', 'Accounts Receivable', 'receivable', True),
            ('210000', 'Accounts Payable', 'payable', True),
            ('100000', 'Fixed Assets', 'asset', False),
            ('300000', 'Capital', 'equity', False),
            ('300001', 'Retained Earnings', 'equity', False),
            ('400000', 'Product Sales', 'income', False),
            ('600000', 'Cost of Goods Sold', 'expense', False),
            ('610000', 'Office Expense', 'expense', False),
        ]

        account_objs = {}
        for code, name, type_code, reconcile in accounts_data:
            obj, created = Account.objects.get_or_create(
                code=code, 
                defaults={
                    'name': name, 
                    'account_type': type_objs[type_code],
                    'reconcile': reconcile
                }
            )
            account_objs[name] = obj
            if created:
                self.stdout.write(f"Created Account: {name}")

        # 3. Journals
        journals_data = [
            ('Customer Invoices', 'INV', 'sale'),
            ('Vendor Bills', 'BILL', 'purchase'),
            ('Bank', 'BNK', 'bank'),
            ('Cash', 'CSH', 'cash'),
            ('Miscellaneous', 'MISC', 'general'),
        ]
        
        journal_objs = {}
        for name, code, jtype in journals_data:
            obj, created = Journal.objects.get_or_create(code=code, defaults={'name': name, 'type': jtype})
            journal_objs[code] = obj

        # 4. Create Random Transactions (if none exist)
        if JournalEntry.objects.exists():
            self.stdout.write("Data already exists, skipping transaction creation.")
            return

        self.stdout.write("Creating Test Transactions...")
        
        # Start Date
        start_date = date(2026, 1, 1)
        
        # A. Capital Injection
        je = JournalEntry.objects.create(
            name='MISC/2026/0001', date=start_date, journal=journal_objs['MISC'], state='posted', ref='Initial Capital'
        )
        JournalItem.objects.create(entry=je, account=account_objs['Main Bank'], debit=50000, credit=0)
        JournalItem.objects.create(entry=je, account=account_objs['Capital'], debit=0, credit=50000)

        # B. Sales (Invoices)
        for i in range(10):
            day_offset = random.randint(1, 30)
            txn_date = start_date + timedelta(days=day_offset)
            amount = random.randint(100, 1000)
            
            je = JournalEntry.objects.create(
                date=txn_date, journal=journal_objs['INV'], state='posted', ref=f'INV-TEST-{i}'
            )
            # Debit AR, Credit Income
            JournalItem.objects.create(entry=je, account=account_objs['Accounts Receivable'], debit=amount, credit=0)
            JournalItem.objects.create(entry=je, account=account_objs['Product Sales'], debit=0, credit=amount)

        # C. Expenses (Bills)
        for i in range(5):
            day_offset = random.randint(1, 30)
            txn_date = start_date + timedelta(days=day_offset)
            amount = random.randint(50, 500)
            
            je = JournalEntry.objects.create(
                date=txn_date, journal=journal_objs['BILL'], state='posted', ref=f'BILL-TEST-{i}'
            )
            # Debit Expense, Credit AP
            JournalItem.objects.create(entry=je, account=account_objs['Office Expense'], debit=amount, credit=0)
            JournalItem.objects.create(entry=je, account=account_objs['Accounts Payable'], debit=0, credit=amount)

        self.stdout.write(self.style.SUCCESS("Successfully seeded accounts and test data."))
