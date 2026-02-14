import os
import django
import sys
from decimal import Decimal
from datetime import date

# Setup Django Environment
sys.path.append(os.path.join(os.getcwd(), 'src'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from sales.models import Invoice, InvoiceLine, SaleOrder, SaleOrderLine, Customer
from accounts.models import Tax, Account, Journal, JournalItem, AccountType
from inventory.models import Product, Uom, StockLocation
from django.db.models import Sum

def test_sales_accounting():
    print("=== Testing Sales -> Accounting Reports ===")
    
    # 1. Setup Data
    # Accounts
    t_income, _ = AccountType.objects.get_or_create(name="Income", code="inc", type="income")
    t_receivable, _ = AccountType.objects.get_or_create(name="Receivable", code="recv", type="receivable")
    t_asset, _ = AccountType.objects.get_or_create(name="Current Assets", code="curr_asset", type="asset")
    t_liability, _ = AccountType.objects.get_or_create(name="Current Liab", code="curr_liab", type="payable") # Simplified for Tax
    
    acc_income, _ = Account.objects.get_or_create(code="TEST_INC_40", defaults={'name': 'Test Sales', 'account_type': t_income})
    acc_recv, _ = Account.objects.get_or_create(code="TEST_AR_12", defaults={'name': 'Test AR', 'account_type': t_receivable})
    acc_tax_out, _ = Account.objects.get_or_create(code="TEST_TAX_22", defaults={'name': 'Test Tax Liability', 'account_type': t_liability})
    
    # Update types just in case they existed and were wrong
    acc_income.account_type = t_income
    acc_income.save()
    acc_recv.account_type = t_receivable
    acc_recv.save()
    
    # Journals
    j_sales, _ = Journal.objects.get_or_create(code="TEST_INV", defaults={'name': 'Test Invoices', 'type': 'sale'})
    
    # Customer
    cust, _ = Customer.objects.get_or_create(name="Test Customer Accounting", defaults={
        'property_account_receivable': acc_recv,
        # 'property_account_payable': ...
    })
    cust.property_account_receivable = acc_recv # Enforce
    cust.save()
    
    # Product
    uom, _ = Uom.objects.get_or_create(name="Unit")
    prod, _ = Product.objects.get_or_create(name="Service Prod Test", defaults={
        'type': 'service',
        'uom': uom,
        'standard_price': 100,
        'list_price': 200,
        'property_account_income': acc_income
    })
    prod.property_account_income = acc_income # Enforce
    prod.save()
    
    # Tax (GST 18%)
    tax, _ = Tax.objects.get_or_create(name="GST 18% Test", defaults={
        'amount': 18,
        'amount_type': 'percent', 
        'type_tax_use': 'sale',
        'tax_scope': 'GST',
        'account': acc_tax_out
    })
    tax.account = acc_tax_out # Enforce
    tax.save()
    
    print("\n--- [Scenario 1] Direct Invoice ---")
    # Create Invoice: 100 + 18 tax = 118
    inv = Invoice.objects.create(customer=cust, type='out_invoice')
    line = InvoiceLine.objects.create(
        invoice=inv, 
        product=prod, 
        quantity=1, 
        price_unit=1000, 
        taxes=tax # Single TAX FK
    )
    # Re-save line to compute
    line.compute_taxes() # Subtotal 1000, Tax 180, Total 1180
    inv.save() # Total 1180
    
    print(f"Invoice Created: {inv.name}, Total: {inv.amount_total}")
    
    # Post
    try:
        inv.action_invoice_post()
        print("Invoice Posted Successfully.")
    except Exception as e:
        print(f"Post Failed: {e}")
        return

    # Verify Journal Entries
    items = JournalItem.objects.filter(entry__ref=inv.name)
    print(f"Journal Items Generated: {items.count()}")
    for item in items:
        print(f" - {item.account.name}: Dr {item.debit} | Cr {item.credit}")
        
    # Verify P&L (Income)
    # Income should be Credit 1000
    income_val = JournalItem.objects.filter(
        account__account_type__type='income', 
        entry__ref=inv.name
    ).aggregate(Sum('credit'))['credit__sum'] or Decimal(0)
    
    print(f"P&L Income Impact: {income_val} (Expected: 1000.00)")
    if income_val == Decimal('1000.00'):
        print("PASS: Income Credited Correctly")
    else:
        print("FAIL: Income Calculation Incorrect")

    # Verify Balance Sheet (Receivable)
    # Receivable should be Debit 1180
    recv_val = JournalItem.objects.filter(
        account__account_type__type='receivable', 
        entry__ref=inv.name
    ).aggregate(Sum('debit'))['debit__sum'] or Decimal(0)
    
    print(f"Balance Sheet AR Impact: {recv_val} (Expected: 1180.00)")
    if recv_val == Decimal('1180.00'):
        print("PASS: AR Debited Correctly")
    else:
        print("FAIL: AR Calculation Incorrect")
        
    # Verify Tax Liability
    tax_val = JournalItem.objects.filter(
        account=acc_tax_out,
        entry__ref=inv.name
    ).aggregate(Sum('credit'))['credit__sum'] or Decimal(0)
    print(f"Tax Liability Impact: {tax_val} (Expected: 180.00)")
    
    
    print("\n--- [Scenario 2] Quotation -> Invoice ---")
    # Quote
    so = SaleOrder.objects.create(customer=cust)
    so_line = SaleOrderLine.objects.create(
        order=so,
        product=prod,
        quantity=2,
        price_unit=500, # 1000 Total
        taxes=tax
    )
    so.save()
    print(f"SO Created: {so.name}")
    
    # Confirm
    so.state = 'sale'
    so.save()
    print("SO Confirmed.")
    
    # Create Invoice (Manual Logic Simulation as strictly mostly manual in Django Admin for now)
    # We create a new invoice and link it? Or does SO have a method?
    # Checking models... no direct `create_invoice` method on SO model seen earlier, logic usually in Service/Admin action.
    # Let's verify if `SaleOrder` impacts accounts directly? NO. Only Invoices do.
    # So we must create an Invoice linked to this SO.
    
    inv_so = Invoice.objects.create(customer=cust, type='out_invoice') # In future link SO
    inv_line_so = InvoiceLine.objects.create(
        invoice=inv_so,
        product=prod,
        quantity=2,
        price_unit=500,
        taxes=tax
    )
    inv_line_so.compute_taxes()
    inv_so.save()
    
    print(f"Invoice from SO Created: {inv_so.name}, Total: {inv_so.amount_total}")
    inv_so.action_invoice_post()
    print("Invoice Posted.")
    
    # Verify Double Impact
    total_income = JournalItem.objects.filter(
        account__account_type__type='income',
        entry__state='posted'
    ).aggregate(Sum('credit'))['credit__sum']
    
    # inclusive of previous tests
    print(f"Total Cumulative Income: {total_income}")

if __name__ == '__main__':
    test_sales_accounting()
