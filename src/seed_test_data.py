import os
import django
import sys
from decimal import Decimal

# Setup Django Environment
# Use current working directory to allow running from /app in Docker
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import Account, AccountType, Journal, Tax, JournalEntry, JournalItem
from core.models import Sequence, CompanyConfiguration
import datetime
from inventory.models import Uom, StockLocation, Product
from finance.models import PaymentMethod
from sales.models import Customer
from purchase.models import Vendor
from inventory_fifo.models import Product as FifoProduct, ProductAccount as FifoProductAccount, Warehouse as FifoWarehouse

def seed_everything():
    print("=== Comprehensive Master Data Seeding ===")
    
    # 1. Company Config
    config = CompanyConfiguration.get_solo()
    config.currency_code = 'USD'
    config.tax_name = 'VAT'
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
        ('100000', 'Current Assets', 'asset'),
        ('101000', 'Bank', 'bank'),
        ('101001', 'Cash', 'bank'),
        ('110000', 'Account Receivable', 'receivable'),
        ('100100', 'Stock Valuation', 'asset'),
        ('210000', 'Account Payable', 'payable'),
        ('200100', 'Stock Interim (Received)', 'liability'),
        ('220100', 'VAT Payable', 'liability'),
        ('220200', 'VAT Input', 'asset'),
        ('300000', 'Capital', 'equity'),
        ('400000', 'Product Sales', 'income'),
        ('600000', 'Cost of Goods Sold', 'expense'),
        ('610000', 'Operating Expenses', 'expense'),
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

    # 3.1 Set Default Product Accounts
    config.default_account_income = acc_map.get('400000')
    config.default_account_expense = acc_map.get('600000')
    config.default_account_stock = acc_map.get('100100')
    config.default_account_stock_in = acc_map.get('200100')
    config.default_account_stock_out = acc_map.get('100100')
    config.save()
    print("3.1 Default Product Accounts Set in Config.")

    # 4. Journals
    journals = [
        ('INV', 'Customer Invoices', 'sale', '400000', '400000'),
        ('BILL', 'Vendor Bills', 'purchase', '610000', '610000'),
        ('BNK1', 'Bank', 'bank', '101000', '101000'),
        ('CSH1', 'Cash', 'cash', '101001', '101001'),
        ('GEN', 'General', 'general', None, None),
        ('STK', 'Stock Journal', 'general', None, None),
    ]
    
    for code, name, j_type, def_dr, def_cr in journals:
        Journal.objects.get_or_create(code=code, defaults={
            'name': name,
            'type': j_type,
            'default_debit_account': acc_map.get(def_dr),
            'default_credit_account': acc_map.get(def_cr)
        })
    print("4. Journals Created.")

    # 5. Taxes
    taxes = [
        ('VAT 15% Sale', 'sale', 15.0, '220100', 'VAT'),
        ('VAT 15% Purchase', 'purchase', 15.0, '220200', 'VAT'),
        ('GST 5% Sale', 'sale', 5.0, '220100', 'GST'),
        ('GST 5% Purchase', 'purchase', 5.0, '220200', 'GST'),
    ]
    tax_map = {}
    for name, use, rate, acc_code, scope in taxes:
        tax, created = Tax.objects.get_or_create(name=name, defaults={
            'type_tax_use': use,
            'amount': rate,
            'account': acc_map.get(acc_code),
            'tax_scope': scope
        })
        tax_map[name] = tax
    print("5. Taxes Created.")

    # 6. UOM & Locations
    uom_units, _ = Uom.objects.get_or_create(name="Units")
    uom_kg, _ = Uom.objects.get_or_create(name="kg")
    
    loc_main, _ = StockLocation.objects.get_or_create(name="Main Warehouse", defaults={'usage': 'internal'})
    loc_cust, _ = StockLocation.objects.get_or_create(name="Customers", defaults={'usage': 'customer'})
    loc_vend, _ = StockLocation.objects.get_or_create(name="Vendors", defaults={'usage': 'supplier'})
    print("6. Inventory Config Created.")

    # 7. Sequences
    seqs = [
        ('sale.order', 'Sales Order', 'SO/%(year)s/'),
        ('purchase.order', 'Purchase Order', 'PO/%(year)s/'),
        ('account.invoice', 'Customer Invoice', 'INV/%(year)s/'),
        ('account.bill', 'Vendor Bill', 'BILL/%(year)s/'),
        ('stock.picking', 'Stock Picking', 'WH/%(year)s/'),
    ]
    for code, name, prefix in seqs:
        Sequence.objects.get_or_create(code=code, defaults={'name': name, 'prefix': prefix})
    print("7. Sequences Created.")

    # 8. Payment Methods
    PaymentMethod.objects.get_or_create(code="bank", defaults={'name': "Bank Transfer", 'type': 'bank', 'account': acc_map.get('101000')})
    PaymentMethod.objects.get_or_create(code="cash", defaults={'name': "Cash", 'type': 'cash', 'account': acc_map.get('101001')})
    print("8. Payment Methods Created.")

    # 9. Partners (Customers & Vendors)
    cust1 = Customer.objects.filter(name="John Doe").first()
    if not cust1:
        cust1 = Customer.objects.create(name="John Doe", email='john@example.com', phone='555-0198', address_line1='123 Elm Street', city='Springfield', customer_type='individual', property_account_receivable=acc_map.get('110000'), property_account_payable=acc_map.get('210000'))
    
    cust2 = Customer.objects.filter(name="ACME Corp").first()
    if not cust2:
        cust2 = Customer.objects.create(name="ACME Corp", email='contact@acmecorp.com', phone='1-800-555-ACME', address_line1='456 Corporate Blvd', city='Metropolis', customer_type='company', tax_number='TAX123456', property_account_receivable=acc_map.get('110000'), property_account_payable=acc_map.get('210000'))

    vend1 = Vendor.objects.filter(name="Global Supplies LLC").first()
    if not vend1:
        vend1 = Vendor.objects.create(name="Global Supplies LLC", email='sales@globalsupplies.com', phone='555-0100', address_line1='789 Warehouse Row', city='Industry City', property_account_payable=acc_map.get('210000'), property_account_receivable=acc_map.get('110000'))
    
    print("9. Sample Partners Created.")

    # 10. Products
    products = [
        ('Laptop Pro', 'product', 1200.00, 800.00, uom_units),
        ('Desk Chair', 'product', 150.00, 60.00, uom_units),
        ('Consulting Service', 'service', 200.00, 0.00, uom_units),
        ('Keyboard Wireless', 'product', 45.00, 20.00, uom_units),
    ]
    
    for name, ptype, l_price, s_price, uom in products:
        p, created = Product.objects.get_or_create(name=name, defaults={
            'type': ptype,
            'list_price': l_price,
            'standard_price': s_price,
            'uom': uom,
        })
        if created and ptype == 'product':
            # Link a default tax
            p.taxes.add(tax_map['VAT 15% Sale'])
    print("10. Sample Products Created.")

    # 11. FIFO Inventory
    fifo_product, _ = FifoProduct.objects.get_or_create(
        product_code='FIFO-TEST-01',
        defaults={'product_name': 'FIFO Test Widget'}
    )
    if not hasattr(fifo_product, 'accounts'):
        FifoProductAccount.objects.create(
            product=fifo_product, sales_account_id=1, cogs_account_id=2,
            inventory_account_id=3, purchase_account_id=4,
            sales_return_account_id=5, inventory_adjustment_account_id=6
        )
    FifoWarehouse.objects.get_or_create(warehouse_name='Main Depot', location='NY')
    print("11. FIFO Master Data Seeded.")

    # 12. Aged Report Demo Data
    create_sample_aged_entries(acc_map)
    print("12. Aged Report Demo Data Seeded.")

    print("\n=== All Master Data Seeded Successfully ===")

def create_sample_aged_entries(acc_map):
    print("--- Generating Aged Report Demo Data ---")
    from django.db.models import Q
    today = datetime.date.today()
    ar_acc = acc_map.get('110000')
    ap_acc = acc_map.get('210000')
    rev_acc = acc_map.get('400000')
    exp_acc = acc_map.get('610000')
    
    sale_j = Journal.objects.filter(type='sale').first()
    purc_j = Journal.objects.filter(type='purchase').first()
    
    if not sale_j or not purc_j:
        print("Skipping aged data: Journals not found.")
        return

    partners = ["Global Solutions Ltd", "Modern Tech Corp", "Vintage Supplies", "Apex Logistics", "North Star Inc"]
    partner_objs = {p: Customer.objects.get_or_create(name=p)[0] for p in partners}

    def add_entry(partner, acc_main, acc_offset, journal, amount, days_ago, is_debit, ref):
        entry_date = today - datetime.timedelta(days=days_ago)
        entry_name = f"SEED/AGED/{journal.code}/{ref}"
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

    # Invoices (Receivable)
    add_entry(partner_objs["Global Solutions Ltd"], ar_acc, rev_acc, sale_j, Decimal('1250.00'), 2, True, "INV/2026/01")
    add_entry(partner_objs["Vintage Supplies"], ar_acc, rev_acc, sale_j, Decimal('3200.00'), 7, True, "INV/2026/02")
    add_entry(partner_objs["Apex Logistics"], ar_acc, rev_acc, sale_j, Decimal('15000.00'), 25, True, "INV/2026/03")
    
    # Bills (Payable)
    add_entry(partner_objs["Vintage Supplies"], ap_acc, exp_acc, purc_j, Decimal('2200.00'), 3, False, "BILL/2026/01")
    add_entry(partner_objs["Apex Logistics"], ap_acc, exp_acc, purc_j, Decimal('1100.00'), 6, False, "BILL/2026/02")
    add_entry(partner_objs["Modern Tech Corp"], ap_acc, exp_acc, purc_j, Decimal('5500.00'), 18, False, "BILL/2026/03")

if __name__ == "__main__":
    seed_everything()
