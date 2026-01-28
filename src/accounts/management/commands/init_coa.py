from django.core.management.base import BaseCommand
from accounts.models import AccountType, Account, Journal
from finance.models import PaymentMethod
from inventory.models import Product
from sales.models import Customer
from core.models import CompanyConfiguration

class Command(BaseCommand):
    help = 'Initialize Default Chart of Accounts and Journals'

    def handle(self, *args, **kwargs):
        self.stdout.write("Initializing Accounting Data...")

        # 1. Account Types
        types = {
            'asset': 'Asset',
            'liability': 'Liability',
            'equity': 'Equity',
            'income': 'Income',
            'expense': 'Expense',
        }
        type_objs = {}
        for code, name in types.items():
            obj, _ = AccountType.objects.get_or_create(code=code, defaults={'name': name, 'type': code})
            type_objs[code] = obj

        # 2. Standard Accounts
        accounts_data = [
            # Code, Name, Type Code, Reconcile
            ('101000', 'Cash', 'asset', True),
            ('102000', 'Bank', 'asset', True),
            ('120000', 'Accounts Receivable', 'asset', True),
            ('210000', 'Accounts Payable', 'liability', True),
            ('400000', 'Product Sales', 'income', False),
            ('600000', 'Cost of Goods Sold', 'expense', False),
            ('610000', 'Expenses', 'expense', False),
        ]
        
        acct_map = {}
        for code, name, type_code, reconcile in accounts_data:
            obj, created = Account.objects.get_or_create(
                code=code, 
                defaults={
                    'name': name,
                    'account_type': type_objs[type_code],
                    'reconcile': reconcile
                }
            )
            acct_map[name] = obj
            if created:
                self.stdout.write(f"Created Account: {name}")

        # 3. Journals
        journals_data = [
            # Name, Code, Type, Default Debit, Default Credit
            ('Customer Invoices', 'INV', 'sale', acct_map['Accounts Receivable'], acct_map['Product Sales']),
            ('Vendor Bills', 'BILL', 'purchase', acct_map['Expenses'], acct_map['Accounts Payable']),
            ('Bank', 'BNK', 'bank', acct_map['Bank'], acct_map['Bank']),
            ('Cash', 'CSH', 'cash', acct_map['Cash'], acct_map['Cash']),
            ('Miscellaneous', 'MISC', 'general', None, None),
        ]

        for name, code, jtype, debit, credit in journals_data:
            Journal.objects.get_or_create(
                code=code,
                defaults={
                    'name': name,
                    'type': jtype,
                    'default_debit_account': debit,
                    'default_credit_account': credit
                }
            )

        # 4. Payment Methods
        PaymentMethod.objects.get_or_create(code='cash', defaults={'name': 'Cash', 'type': 'cash', 'account': acct_map['Cash']})
        PaymentMethod.objects.get_or_create(code='bank', defaults={'name': 'Bank Transfer', 'type': 'bank', 'account': acct_map['Bank']})

        # 5. Auto-Link Properties (The "Expert" Magic)
        # Update existing Products
        Product.objects.filter(property_account_income__isnull=True).update(property_account_income=acct_map['Product Sales'])
        Product.objects.filter(property_account_expense__isnull=True).update(property_account_expense=acct_map['Cost of Goods Sold'])
        self.stdout.write("Updated Products with default accounts.")

        # Update existing Customers
        Customer.objects.filter(property_account_receivable__isnull=True).update(property_account_receivable=acct_map['Accounts Receivable'])
        Customer.objects.filter(property_account_payable__isnull=True).update(property_account_payable=acct_map['Accounts Payable'])
        self.stdout.write("Updated Customers with default accounts.")
        
        self.stdout.write(self.style.SUCCESS("Accounting Initialization Complete. You can now post invoices."))
