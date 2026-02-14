import os
import django
import sys
from decimal import Decimal
from django.core.exceptions import ValidationError

# Setup Django Environment
sys.path.append('c:\\Users\\krgop\\Documents\\ERP-Modules\\src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import Account, AccountType, Journal, JournalEntry, Tax
from sales.models import Customer, Invoice, InvoiceLine, SaleOrder, SaleOrderLine
from purchase.models import Vendor, VendorBill, VendorBillLine, PurchaseOrder, PurchaseOrderLine, GoodsReceipt
from finance.models import Payment, PaymentMethod
from inventory.models import Product, Uom, StockLocation
from django.utils import timezone

def setup_master_data():
    print("--- Setting up Master Data ---")
    # Account Types
    atype_asset, _ = AccountType.objects.get_or_create(name="Current Assets", code="asset", type="asset")
    atype_liab, _ = AccountType.objects.get_or_create(name="Current Liabilities", code="liab", type="liability")
    atype_inc, _ = AccountType.objects.get_or_create(name="Income", code="inc", type="income")
    atype_exp, _ = AccountType.objects.get_or_create(name="Expenses", code="exp", type="expense")
    atype_bank, _ = AccountType.objects.get_or_create(name="Bank", code="bank", type="bank")

    # Accounts
    dct_recv, _ = Account.objects.get_or_create(code="110100", defaults={'name': "Account Receivable", 'account_type': atype_asset, 'reconcile': True})
    dct_pay, _ = Account.objects.get_or_create(code="210100", defaults={'name': "Account Payable", 'account_type': atype_liab, 'reconcile': True})
    dct_bank, _ = Account.objects.get_or_create(code="101000", defaults={'name': "Bank", 'account_type': atype_bank})
    dct_sale, _ = Account.objects.get_or_create(code="400100", defaults={'name': "Product Sales", 'account_type': atype_inc})
    dct_cost, _ = Account.objects.get_or_create(code="600100", defaults={'name': "Cost of Goods Sold", 'account_type': atype_exp})
    dct_tax_out, _ = Account.objects.get_or_create(code="220100", defaults={'name': "GST Payable", 'account_type': atype_liab})
    dct_tax_in, _ = Account.objects.get_or_create(code="220200", defaults={'name': "GST Input", 'account_type': atype_asset})
    
    # New Stock Valuation Accounts
    dct_stock, _ = Account.objects.get_or_create(code="100100", defaults={'name': "Stock Valuation", 'account_type': atype_asset})
    dct_stock_in, _ = Account.objects.get_or_create(code="200100", defaults={'name': "Stock Interim (Received)", 'account_type': atype_liab})

    # Journals
    j_sale, _ = Journal.objects.get_or_create(code="INV", defaults={'name': "Customer Invoices", 'type': "sale", 'default_debit_account': dct_sale, 'default_credit_account': dct_sale})
    j_bill, _ = Journal.objects.get_or_create(code="BILL", defaults={'name': "Vendor Bills", 'type': "purchase", 'default_debit_account': dct_cost, 'default_credit_account': dct_cost})
    j_bank, _ = Journal.objects.get_or_create(code="BNK1", defaults={'name': "Bank", 'type': "bank", 'default_debit_account': dct_bank, 'default_credit_account': dct_bank})
    j_gen, _ = Journal.objects.get_or_create(code="GEN", defaults={'name': "General", 'type': "general"})
    j_stk, _ = Journal.objects.get_or_create(code="STK", defaults={'name': "Stock Journal", 'type': "general"})

    # Tax
    tax_out, _ = Tax.objects.get_or_create(name="GST 5% Output", defaults={'type_tax_use': 'sale', 'amount_type': 'percent', 'amount': 5.0, 'account': dct_tax_out})
    tax_in, _ = Tax.objects.get_or_create(name="GST 5% Input", defaults={'type_tax_use': 'purchase', 'amount_type': 'percent', 'amount': 5.0, 'account': dct_tax_in})

    # Product
    uom, _ = Uom.objects.get_or_create(name="Units")
    prod, _ = Product.objects.get_or_create(name="Audit Product", defaults={
        'type': 'product', 
        'list_price': 100.0, 
        'standard_price': 50.0,
        'uom': uom,
        'property_account_income': dct_sale,
        'property_account_expense': dct_cost,
    })
    # Update properties for existing product
    prod.property_account_stock = dct_stock
    prod.property_account_stock_in = dct_stock_in
    prod.save()
    prod.taxes.add(tax_out)

    # Partners
    cust, _ = Customer.objects.get_or_create(name="Audit Customer", defaults={'property_account_receivable': dct_recv, 'property_account_payable': dct_pay})
    # Set Credit Limit
    cust.credit_limit = 2000.00
    cust.save()
    
    vend, _ = Vendor.objects.get_or_create(name="Audit Vendor", defaults={'property_account_payable': dct_pay, 'property_account_receivable': dct_recv})
    
    # Payment Method
    pm_bank, _ = PaymentMethod.objects.get_or_create(code="bank", defaults={'name': "Bank Transfer", 'type': "bank", 'account': dct_bank})

    return {'product': prod, 'customer': cust, 'vendor': vend, 'pm': pm_bank, 'tax_out': tax_out, 'tax_in': tax_in}

def print_journal_entry(entry):
    print(f"\n[Entry] {entry.name} | Journal: {entry.journal.code} | Ref: {entry.ref} | State: {entry.state}")
    print(f"{'Account':<30} | {'Partner':<20} | {'Debit':>10} | {'Credit':>10} | Label")
    print("-" * 100)
    total_dr, total_cr = 0, 0
    for line in entry.items.all():
        print(f"{line.account.name:<30} | {str(line.partner) if line.partner else '':<20} | {line.debit:>10.2f} | {line.credit:>10.2f} | {line.label}")
        total_dr += line.debit
        total_cr += line.credit
    print("-" * 100)
    print(f"{'Total':<53} | {total_dr:>10.2f} | {total_cr:>10.2f}")

def run_audit():
    data = setup_master_data()
    prod = data['product']
    cust = data['customer']
    vend = data['vendor']
    
    # 1. Invoice Posting & Due Date
    print("\n\n=== Test 1: Customer Invoice Posting & Due Date ===")
    inv = Invoice.objects.create(customer=cust, type='out_invoice', payment_terms='30_days')
    InvoiceLine.objects.create(invoice=inv, product=prod, quantity=10, price_unit=100) # 1000 + 50 Tax
    # Force tax compute
    for l in inv.lines.all(): l.compute_taxes()
    inv.save()
    
    print(f"Invoice Created: {inv.name}, Total: {inv.amount_total}")
    print(f"Checking Due Date... Invoice Date: {inv.date_invoice.date()}, Due Date: {inv.date_due}")
    
    if inv.date_due and (inv.date_due - inv.date_invoice.date()).days == 30:
        print("PASS: Due Date calculated correctly (30 days).")
    else:
        print(f"FAIL: Due Date mismatch. Expected +30 days.")

    inv.action_invoice_post()
    
    # Check Entries
    entries = JournalEntry.objects.filter(ref=inv.name)
    if entries.exists():
        print_journal_entry(entries.first())
    else:
        print("FAILED: No Journal Entry found for Invoice.")

    # 2. Payment Receipt
    print("\n\n=== Test 2: Payment Receipt ===")
    pay = Payment.objects.create(
        date=timezone.now().date(),
        amount=inv.amount_total,
        payment_method=data['pm'],
        partner=cust,
        payment_type='inbound',
        ref=f"Pay {inv.name}"
    )
    pay.action_post()
    if pay.journal_entry:
        print_journal_entry(pay.journal_entry)
        pass
    else:
        print("FAILED: No Journal Entry found for Payment.")

    # 3. Vendor Bill Posting
    print("\n\n=== Test 3: Vendor Bill Posting ===")
    bill = VendorBill.objects.create(vendor=vend, vendor_reference="INV-V-001")
    VendorBillLine.objects.create(bill=bill, product=prod, quantity=10, price_unit=50) # 500
    l = bill.lines.first()
    l.taxes.add(data['tax_in'])
    l.compute_taxes()
    bill.save()
    
    bill.action_post()
    entries = JournalEntry.objects.filter(ref__startswith=bill.name)
    if entries.exists():
        print("PASS: Bill Journal Entry Created.")
    else:
        print("FAILED: No Journal Entry found for Vendor Bill.")

    # 4. GRN Posting
    print("\n\n=== Test 4: GRN Posting (Stock Move Accounting) ===")
    po = PurchaseOrder.objects.create(vendor=vend)
    PurchaseOrderLine.objects.create(order=po, product=prod, quantity=5, price_unit=50)
    po.save() 
    
    # Create GRN
    grn = GoodsReceipt.objects.create(purchase_order=po)
    grn.process_receipt()
    print(f"GRN Processed: {grn.name}")
    
    # Check entries with "Stock Valuation" in ref or related to GRN
    grn_entries = JournalEntry.objects.filter(ref__contains=grn.name)
    if grn_entries.exists():
        print_journal_entry(grn_entries.first())
        print("PASS: GRN Journal Entry Created.")
    else:
        print("FAIL: No Journal Entry found for GRN.")

    # 5. Credit Limit Enforcement
    print("\n\n=== Test 5: Credit Limit Enforcement ===")
    print(f"Customer Credit Limit: {cust.credit_limit}")
    
    # Invoice 1 (1050) + Payment (1050) -> Balance 0?
    # Wait, in Test 2 we created a Payment but Logic to allocate it to Invoice (Reconciliation) is not fully active in 'unpaid_sum' calc logic?
    # Our calc logic uses: unpaid_sum = Invoice.objects.filter(state='posted').aggregate...
    # It does NOT deduct payments yet (Simple logic).
    # So 'unpaid_sum' will be 1050 (from Test 1). 
    
    # Try to create Order for 1500. Total 2550 > 2000 Limit.
    print("Attempting to Confirm Sale Order for 1500 (Total Debt would be 2550 > 2000)...")
    
    so = SaleOrder.objects.create(customer=cust)
    SaleOrderLine.objects.create(order=so, product=prod, quantity=15, price_unit=100) # 1500
    so.save()
    
    try:
        so.state = 'sale'
        so.save()
        print("FAIL: Sale Order Confirmed despite exceeding limits.")
    except ValidationError as e:
        print(f"PASS: Blocked with error: {e}")
    except Exception as e:
        print(f"FAIL: Unexpected error: {e}")


if __name__ == "__main__":
    run_audit()
