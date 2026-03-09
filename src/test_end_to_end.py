import os
import django
import sys
from decimal import Decimal
from django.utils import timezone

# Setup Django
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import Account, AccountType, Journal, JournalEntry, JournalItem, Tax
from purchase.models import PurchaseOrder, PurchaseOrderLine, GoodsReceipt, VendorBill, VendorBillLine, Vendor
from sales.models import SaleOrder, SaleOrderLine, Invoice, InvoiceLine, Customer
from inventory.models import Product, Uom, StockMove, StockQuant, StockLocation
from core.models import CompanyConfiguration
from finance.models import Payment, PaymentMethod

def setup_data():
    print("--- 1. Setup Master Data ---")
    # Ensure Accounts
    atype_asset, _ = AccountType.objects.get_or_create(code="asset", defaults={'name': "Assets", 'type': "asset"})
    atype_inc, _ = AccountType.objects.get_or_create(code="inc", defaults={'name': "Income", 'type': "income"})
    atype_exp, _ = AccountType.objects.get_or_create(code="exp", defaults={'name': "Expenses", 'type': "expense"})
    atype_liab, _ = AccountType.objects.get_or_create(code="liab", defaults={'name': "Liabilities", 'type': "liability"})
    
    acc_stock, _ = Account.objects.get_or_create(code="101000", defaults={'name': "Stock Asset", 'account_type': atype_asset})
    acc_cogs, _ = Account.objects.get_or_create(code="600000", defaults={'name': "COGS", 'account_type': atype_exp})
    acc_sales, _ = Account.objects.get_or_create(code="400000", defaults={'name': "Sales", 'account_type': atype_inc})
    acc_recv, _ = Account.objects.get_or_create(code="110000", defaults={'name': "Receivable", 'account_type': atype_asset})
    acc_pay, _ = Account.objects.get_or_create(code="210000", defaults={'name': "Payable", 'account_type': atype_liab})
    
    # Journals
    j_stk, _ = Journal.objects.get_or_create(code="STK", defaults={'name': "Stock", 'type': "general"})
    j_sale, _ = Journal.objects.get_or_create(code="INV", defaults={'name': "Invoices", 'type': "sale"})
    j_bill, _ = Journal.objects.get_or_create(code="BILL", defaults={'name': "Bills", 'type': "purchase"})

    # Config Defaults
    config = CompanyConfiguration.get_solo()
    config.default_account_income = acc_sales
    config.default_account_expense = acc_cogs
    config.default_account_stock = acc_stock
    config.default_account_stock_in = acc_pay
    config.default_account_stock_out = acc_stock
    config.save()

    # Product
    uom, _ = Uom.objects.get_or_create(name="Unit")
    prod, _ = Product.objects.get_or_create(name="E2E Product", defaults={
        'type': 'product',
        'list_price': 200.0,
        'standard_price': 100.0,
        'uom': uom,
    })
    # Accts should be applied from defaults automatically
    prod.standard_price = 100.0 # Force cost
    prod.save()
    
    # Partners
    cust, _ = Customer.objects.get_or_create(name="E2E Customer")
    vend, _ = Vendor.objects.get_or_create(name="E2E Vendor", defaults={'property_account_payable': acc_pay, 'property_account_receivable': acc_recv})
    
    return {'prod': prod, 'cust': cust, 'vend': vend}

def run_test():
    data = setup_data()
    prod = data['prod']
    
    # Ensure Stock is 0 initially (or handle if not)
    # Quant Update
    
    print("\n--- 2. Purchase Flow (Buy 10 @ 100) ---")
    po = PurchaseOrder.objects.create(vendor=data['vend'])
    PurchaseOrderLine.objects.create(order=po, product=prod, quantity=10, price_unit=100)
    po.save()
    print(f"PO Created: {po.name} for 10 units @ 100")
    
    # Receive
    grn = GoodsReceipt.objects.create(purchase_order=po)
    grn.generate_moves() # Ensure moves created
    grn.process_receipt() # Process (Stock + Acc)
    print(f"GRN Processed. Stock should be +10.")
    
    # Verify Stock
    quant = StockQuant.objects.filter(product=prod, location__usage='internal').first()
    qty = quant.quantity if quant else 0
    print(f"Current Stock: {qty}")
    
    # Verify Stock Journal (GRN)
    last_entry = JournalEntry.objects.filter(journal__code='STK').last()
    print(f"Stock Journal Entry: {last_entry.name} | Ref: {last_entry.ref}")
    
    # Vendor Bill
    bill = VendorBill.objects.create(vendor=data['vend'], vendor_reference="INV-TEST-001")
    VendorBillLine.objects.create(bill=bill, product=prod, quantity=10, price_unit=100)
    bill.action_post()
    print("Vendor Bill Posted.")

    print("\n--- 3. Sales Flow (Sell 5 @ 200) ---")
    so = SaleOrder.objects.create(customer=data['cust'])
    SaleOrderLine.objects.create(order=so, product=prod, quantity=5, price_unit=200)
    so.save()
    
    # Confirm
    so.state = 'sale'
    so.save() # Triggers logic
    print("SO Confirmed.")
    
    # Process Delivery
    moves = StockMove.objects.filter(name__startswith=so.name, state='draft')
    print(f"Found {moves.count()} delivery moves.")
    for move in moves:
        move.process()
        print(f"Processed Delivery: {move.name}")
        
    # Verify Stock
    quant.refresh_from_db()
    print(f"Stock after Delivery: {quant.quantity} (Expected: Previous - 5)")
    
    # Verify COGS Entry
    # Logic in process_stock_move should have created entry
    cogs_entry = JournalEntry.objects.filter(ref__startswith="Unloading").last()
    if cogs_entry:
        print(f"COGS Entry Found: {cogs_entry.name} | Ref: {cogs_entry.ref}")
        for line in cogs_entry.items.all():
            print(f" - {line.account.name}: {line.debit} | {line.credit}")
    else:
        print("FAIL: COGS Entry NOT found.")

    # Invoice
    inv = Invoice.objects.create(customer=data['cust'], type='out_invoice')
    InvoiceLine.objects.create(invoice=inv, product=prod, quantity=5, price_unit=200)
    inv.save()
    inv.action_invoice_post()
    print("Invoice Posted.")
    
    print("\n--- 4. Reporting Check ---")
    # P&L Expected:
    # Sales: 1000 (5 * 200)
    # COGS: 500 (5 * 100)
    # Profit: 500
    
    income = JournalItem.objects.filter(account__account_type__type='income', entry__state='posted').first() # Simplified
    expense = JournalItem.objects.filter(account__account_type__type='expense', entry__state='posted').first()
    
    print("Note: Values below are aggregate of ALL tests, but let's check recent.")
    # Assuming test database was relatively clean or we just look for specific amounts
    
    print("Profit & Loss verification:")
    # We can use the Reporting logic we analyzed earlier
    from reporting.views import ProfitLossView
    view = ProfitLossView()
    # Mock
    view.request = None
    # We can't easily call view methods without request, but we can query directly
    
    total_inc = JournalItem.objects.filter(account__code='400000', entry__state='posted').aggregate(s=django.db.models.Sum('credit'))['s'] or 0
    total_exp = JournalItem.objects.filter(account__code='600000', entry__state='posted').aggregate(s=django.db.models.Sum('debit'))['s'] or 0
    
    print(f"Total Sales (400000): {total_inc}")
    print(f"Total COGS (600000):  {total_exp}")
    print(f"Net Profit:          {total_inc - total_exp}")

if __name__ == "__main__":
    run_test()
