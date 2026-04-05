import os
import sys
import django
from decimal import Decimal

# Setup Django Environment
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import Account, AccountType, Journal, JournalEntry, JournalItem, Tax
from purchase.models import PurchaseOrder, PurchaseOrderLine, GoodsReceipt, VendorBill, VendorBillLine, Vendor, PurchaseRequest, PurchaseRequestLine
from sales.models import SaleOrder, SaleOrderLine, Invoice, InvoiceLine, Customer
from inventory.models import Product, Uom, StockMove, StockQuant, StockLocation
from van_sales.models import VanSession
from van_sales.services import process_van_checkout

def verify_all_journal_entries(ref_prefix, expected_lines):
    """Checks all entries matching prefix to see if combined they satisfy the expected lines."""
    from django.db.models import Q
    if isinstance(ref_prefix, list):
        q = Q()
        for p in ref_prefix:
            q |= Q(ref__icontains=p)
        entries = JournalEntry.objects.filter(q)
    else:
        entries = JournalEntry.objects.filter(ref__icontains=ref_prefix)
        
    combined_map = {}
    for entry in entries:
        # print(f" - Found Entry: {entry.name} (Ref: {entry.ref})")
        for item in entry.items.all():
            acct_name = item.account.name
            val = item.debit - item.credit
            combined_map[acct_name] = combined_map.get(acct_name, 0) + val
            # print(f"   * Found Account: '{acct_name}' (Value: {val})")

    all_ok = True
    print(f" Checking for accounts: {list(expected_lines.keys())}")
    print(f" Accounts found in entries: {list(combined_map.keys())}")
    for ex_acct, ex_val in expected_lines.items():
        matched = False
        for f_acct, f_val in combined_map.items():
            if ex_acct in f_acct:
                matched = True
                if f_val != Decimal(str(ex_val)):
                    print(f" [FAIL] Combined {f_acct}: Expected {ex_val}, Got {f_val}")
                    all_ok = False
        if not matched:
            print(f" [FAIL] Combined {ex_acct} NOT found.")
            all_ok = False
    return all_ok

def run_system_tests():
    print("========================================")
    print("   MindZen ERP - Master System Tests    ")
    print("========================================")
    
    # Prefix for unique test accounts
    p = "SYS"
    
    # 1. Setup Mock Master Data
    print("\n[STEP 1] Setting up integrated test environment...")
    uom, _ = Uom.objects.get_or_create(name="Unit")
    
    # Create Specific Accounts to avoid environment interference
    at_asset, _ = AccountType.objects.get_or_create(code="asset", defaults={'name': "Assets", 'type': "asset"})
    at_inc, _ = AccountType.objects.get_or_create(code="inc", defaults={'name': "Income", 'type': "income"})
    at_exp, _ = AccountType.objects.get_or_create(code="exp", defaults={'name': "Expenses", 'type': "expense"})
    at_recv, _ = AccountType.objects.get_or_create(code="receivable", defaults={'name': "Receivable", 'type': "receivable"})
    
    acc_stock, _ = Account.objects.get_or_create(code="101SYS", defaults={'name': "Stock Asset SYS", 'account_type': at_asset})
    acc_cogs, _ = Account.objects.get_or_create(code="600SYS", defaults={'name': "COGS SYS", 'account_type': at_exp})
    acc_sales, _ = Account.objects.get_or_create(code="400SYS", defaults={'name': "Sales SYS", 'account_type': at_inc})
    acc_recv, _ = Account.objects.get_or_create(code="110SYS", defaults={'name': "Receivable SYS", 'account_type': at_recv})

    prod, _ = Product.objects.get_or_create(name=f"System Test Prod", defaults={
        'type': 'product', 'standard_price': 100, 
        'property_account_stock': acc_stock,
        'property_account_income': acc_sales,
        'property_account_expense': acc_cogs
    })
    # Force update if exists
    prod.property_account_stock = acc_stock
    prod.property_account_income = acc_sales
    prod.property_account_expense = acc_cogs
    prod.save()

    cust, _ = Customer.objects.get_or_create(name=f"System Test Customer", defaults={'property_account_receivable': acc_recv})
    vend, _ = Vendor.objects.get_or_create(name=f"System Test Vendor")
    
    StockQuant.objects.filter(product=prod).update(quantity=0) # Clear stock

    # 2. Purchase Flow
    print("\n[STEP 2] Verifying Purchase to Stock Flow...")
    po = PurchaseOrder.objects.create(vendor=vend)
    PurchaseOrderLine.objects.create(order=po, product=prod, quantity=10, price_unit=100)
    po.state = 'purchase'
    po.save()
    
    grn = GoodsReceipt.objects.create(purchase_order=po)
    grn.process_receipt()
    
    if StockQuant.objects.filter(product=prod, location__usage='internal').first().quantity != 10:
        print(" [FAIL] Stock update failed in Purchase Flow.")
        return False
    print(" [PASS] Stock and GRN Receipt verified.")

    # 3. Sales Flow
    print("\n[STEP 3] Verifying Order to Cash Flow...")
    so = SaleOrder.objects.create(customer=cust)
    SaleOrderLine.objects.create(order=so, product=prod, quantity=5, price_unit=200)
    so.action_confirm()
    
    # Process Delivery
    moves = StockMove.objects.filter(name__startswith=so.name, state='draft')
    for move in moves: move.process()
    
    if StockQuant.objects.filter(product=prod, location__usage='internal').first().quantity != 5:
        print(" [FAIL] Stock update failed in Sales Flow.")
        return False
    print(" [PASS] Delivery and Stock Reservation verified.")

    # 4. Accounting Integrity
    print("\n[STEP 4] Verifying Financial Accounting Integrity...")
    # Check Combined COGS and Stock Values for the Sales
    if not verify_all_journal_entries([so.name], {'COGS': 500, 'Asset': -500}):
        print(" [FAIL] Accounting entries (COGS/Asset) failed.")
        return False
    print(" [PASS] Integrated Accounting entries verified.")

    # 5. Reconciliation & Payments
    print("\n[STEP 5] Verifying Reconciliation & Payments...")
    bill = VendorBill.objects.create(vendor=vend)
    VendorBillLine.objects.create(bill=bill, product=prod, quantity=1, price_unit=500)
    bill.action_post()
    
    # Check residual
    bill_item = JournalItem.objects.filter(entry__ref__icontains=bill.name, account__account_type__type='payable').first()
    if not bill_item or bill_item.amount_residual != Decimal('500.00'):
        print(f" [FAIL] Bill residual is {bill_item.amount_residual if bill_item else 'None'}, expected 500.")
        return False
        
    # Register Payment
    bill.register_payment()
    bill_item.refresh_from_db()
    
    if bill_item.amount_residual != 0 or not bill_item.reconciled:
        print(f" [FAIL] Bill not reconciled after payment. Residual: {bill_item.amount_residual}")
        return False
        
    print(" [PASS] Reconciliation and Payment registration verified.")

    print("\n========================================")
    print("   [SUCCESS] ALL System Tests Passed!   ")
    print("========================================")
    return True

if __name__ == "__main__":
    if not run_system_tests():
        sys.exit(1)
    sys.exit(0)
