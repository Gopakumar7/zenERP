import os
import django
import sys
from decimal import Decimal

# Setup Django Environment
sys.path.append('src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import Account, AccountType, Journal, Tax, JournalEntry, JournalItem
from core.models import Sequence, CompanyConfiguration
from inventory.models import Uom, StockLocation
from finance.models import PaymentMethod
from sales.models import Customer
import datetime

def create_master_data():
    print("=== Initializing Master Data ===")
    
    # 1. Company Config
    config = CompanyConfiguration.get_solo()
    config.currency_code = 'USD'
    config.tax_name = 'GST'
    config.save()
    print("1. Company Config Set.")

    # 2. Account Types
    types = [
        ('asset', 'Current Assets', 'asset'),
        ('liability', 'Current Liabilities', 'liability'),
        ('equity', 'Equity', 'equity'),
        ('income', 'Income', 'income'),
        ('expense', 'Expenses', 'expense'),
        ('receivable', 'Receivable', 'receivable'),
        ('payable', 'Payable', 'payable'),
        ('bank', 'Bank and Cash', 'bank'),
    ]
    type_map = {}
    for code, name, t in types:
        obj, _ = AccountType.objects.get_or_create(code=code, defaults={'name': name, 'type': t})
        type_map[code] = obj
    print("2. Account Types Created.")

    # 3. Chart of Accounts
    accounts = [
        # Assets
        ('100000', 'Current Assets', 'asset'),
        ('101000', 'Bank', 'bank'),
        ('101001', 'Cash', 'bank'),
        ('110000', 'Account Receivable', 'receivable'),
        ('100100', 'Stock Valuation', 'asset'),
        ('120000', 'Fixed Assets', 'asset'),
        # Liabilities
        ('210000', 'Account Payable', 'payable'),
        ('200100', 'Stock Interim (Received)', 'liability'),
        ('220100', 'GST Payable', 'liability'),
        ('220200', 'GST Input', 'asset'),
        # Equity
        ('300000', 'Capital', 'equity'),
        ('300100', 'Retained Earnings', 'equity'),
        # Income
        ('400000', 'Product Sales', 'income'),
        ('400100', 'Service Sales', 'income'),
        # Expense
        ('600000', 'Cost of Goods Sold', 'expense'),
        ('610000', 'Expenses', 'expense'),
    ]
    
    acc_map = {}
    for code, name, t_code in accounts:
        obj, created = Account.objects.get_or_create(code=code, defaults={
            'name': name, 
            'account_type': type_map[t_code]
        })
        if t_code in ['receivable', 'payable']:
            obj.reconcile = True
            obj.save()
        acc_map[code] = obj
    print("3. Chart of Accounts Created.")

    # 4. Journals
    journals = [
        ('INV', 'Customer Invoices', 'sale', '400000', '400000'),
        ('BILL', 'Vendor Bills', 'purchase', '610000', '610000'),
        ('BNK1', 'Bank', 'bank', '101000', '101000'),
        ('CSH1', 'Cash', 'cash', '101001', '101001'),
        ('GEN', 'General', 'general', None, None),
        ('STK', 'Stock Journal', 'general', None, None),
    ]
    
    sale_j_obj = None
    purc_j_obj = None
    for code, name, j_type, def_dr, def_cr in journals:
        j, created = Journal.objects.get_or_create(code=code, defaults={
            'name': name,
            'type': j_type,
            'default_debit_account': acc_map.get(def_dr),
            'default_credit_account': acc_map.get(def_cr)
        })
        if code == 'INV': sale_j_obj = j
        if code == 'BILL': purc_j_obj = j
    print("4. Journals Created.")

    # 5. Taxes
    # Rate, Use, Account
    taxes = [
        ('GST 5% Sale', 'sale', 5.0, '220100'),
        ('GST 5% Purchase', 'purchase', 5.0, '220200'),
    ]
    for name, use, rate, acc_code in taxes:
        Tax.objects.get_or_create(name=name, defaults={
            'type_tax_use': use,
            'amount': rate,
            'account': acc_map.get(acc_code)
        })
    print("5. Taxes Created.")

    # 6. Inventory
    Uom.objects.get_or_create(name="Units")
    Uom.objects.get_or_create(name="kg")
    
    StockLocation.objects.get_or_create(name="Main Warehouse", defaults={'usage': 'internal'})
    StockLocation.objects.get_or_create(name="Customers", defaults={'usage': 'customer'})
    StockLocation.objects.get_or_create(name="Vendors", defaults={'usage': 'supplier'})
    StockLocation.objects.get_or_create(name="Inventory Adjustment", defaults={'usage': 'inventory'})
    print("6. Inventory Locations Created.")

    # 7. Sequences
    seqs = [
        ('sale.order', 'Sales Order', 'SO/%(year)s/'),
        ('purchase.order', 'Purchase Order', 'PO/%(year)s/'),
        ('account.invoice', 'Customer Invoice', 'INV/%(year)s/'),
        ('account.bill', 'Vendor Bill', 'BILL/%(year)s/'),
        ('stock.picking', 'Stock Picking', 'WH/%(year)s/'),
        ('purchase.vendor', 'Vendor', 'VEND/%(year)s/'),
    ]
    for code, name, prefix in seqs:
        Sequence.objects.get_or_create(code=code, defaults={
            'name': name,
            'prefix': prefix
        })
    print("7. Sequences Created.")
    
    # 8. Payment Methods
    PaymentMethod.objects.get_or_create(code="bank", defaults={'name': "Bank Transfer", 'type': 'bank', 'account': acc_map.get('101000')})
    PaymentMethod.objects.get_or_create(code="cash", defaults={'name': "Cash", 'type': 'cash', 'account': acc_map.get('101001')})
    print("8. Payment Methods Created.")

    # 9. Sample Aged Report Data
    create_sample_aged_entries(acc_map, sale_j_obj, purc_j_obj)
    print("9. Sample Aged Report Data Created.")

    print("\n=== Master Data Initialization Complete ===")

def create_sample_aged_entries(acc_map, sale_j, purc_j):
    print("--- Generating Aged Report Demo Data ---")
    today = datetime.date.today()
    ar_acc = acc_map.get('110000')
    ap_acc = acc_map.get('210000')
    rev_acc = acc_map.get('400000')
    exp_acc = acc_map.get('610000')

    partners = ["Global Solutions Ltd", "Modern Tech Corp", "Vintage Supplies", "Apex Logistics", "North Star Inc"]
    partner_objs = {p: Customer.objects.get_or_create(name=p)[0] for p in partners}

    def add_entry(partner, acc_main, acc_offset, journal, amount, days_ago, is_debit, ref):
        entry_date = today - datetime.timedelta(days=days_ago)
        entry_name = f"SEED/{journal.code}/{ref}"
        if JournalEntry.objects.filter(name=entry_name).exists(): return
        
        entry = JournalEntry.objects.create(name=entry_name, date=entry_date, journal=journal, ref=ref, state='posted')
        
        # Main item
        JournalItem.objects.create(
            entry=entry, account=acc_main, partner=partner,
            debit=amount if is_debit else 0,
            credit=0 if is_debit else amount,
            amount_residual=amount, reconciled=False,
            label=f"Seed Aged Entry - {ref}"
        )
        # Offset
        JournalItem.objects.create(
            entry=entry, account=acc_offset,
            debit=0 if is_debit else amount,
            credit=amount if is_debit else 0,
            label=f"Seed Aged Offset - {ref}"
        )

    # Receivables
    add_entry(partner_objs["Global Solutions Ltd"], ar_acc, rev_acc, sale_j, Decimal('1250.00'), 2, True, "INV/2026/001")
    add_entry(partner_objs["Vintage Supplies"], ar_acc, rev_acc, sale_j, Decimal('3200.00'), 7, True, "INV/2026/003")
    add_entry(partner_objs["Apex Logistics"], ar_acc, rev_acc, sale_j, Decimal('15000.00'), 25, True, "INV/2026/005")
    
    # Payables
    add_entry(partner_objs["Vintage Supplies"], ap_acc, exp_acc, purc_j, Decimal('2200.00'), 3, False, "BILL/2026/001")
    add_entry(partner_objs["Apex Logistics"], ap_acc, exp_acc, purc_j, Decimal('1100.00'), 6, False, "BILL/2026/002")
    add_entry(partner_objs["Modern Tech Corp"], ap_acc, exp_acc, purc_j, Decimal('5500.00'), 18, False, "BILL/2026/003")

if __name__ == "__main__":
    create_master_data()
