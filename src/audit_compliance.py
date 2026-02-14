import os
import django
import sys
from decimal import Decimal
from django.utils import timezone
from datetime import timedelta

# Setup Django Environment
sys.path.append('c:\\Users\\krgop\\Documents\\ERP-Modules\\src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from sales.models import Invoice, InvoiceLine, Customer
from accounts.models import JournalEntry
from inventory.models import Product
from simple_history.utils import update_change_reason

def audit_compliance():
    print("=== Compliance Audit ===")
    
    # 1. Change Log Audit (History)
    print("\n[Test 1] Change Logs (Audit Trail)")
    # Create Invoice
    cust = Customer.objects.first()
    if not cust:
        cust = Customer.objects.create(name="Audit Compliance Customer")
        
    inv = Invoice.objects.create(customer=cust, state='draft')
    print(f"Created Invoice: {inv.name} (State: {inv.state})")
    
    # Update Invoice (e.g. change state)
    inv.state = 'posted'
    inv.save()
    update_change_reason(inv, 'Auditor changed state to posted')
    print("Updated Invoice State to 'posted'.")
    
    # Check History
    # Invoice model has 'history'
    try:
        history = inv.history.all()
        print(f"History Count: {history.count()}")
        for h in history[:3]:
            print(f" - {h.history_date}: {h.history_type} by {h.history_user} | State: {h.state} | Reason: {h.history_change_reason}")
        
        if history.count() >= 2:
            print("PASS: Change Log works for Invoice.")
        else:
            print("FAIL: Insufficient history records.")
    except AttributeError:
        print("FAIL: No history attribute on Invoice.")
        
    # Check Journal Entry History (Control)
    print("\n[Test 1b] Journal Entry History")
    je = JournalEntry.objects.first()
    if je:
        if hasattr(je, 'history'):
             print("PASS: JournalEntry has history.")
        else:
             print("FAIL: JournalEntry MISSING history tracking.")
    else:
        print("SKIP: No Journal Entry found.")

    # 2. Backdated Entry Control
    print("\n[Test 2] Backdated Entry Control")
    from core.models import CompanyConfiguration
    
    # Set Lock Date
    config = CompanyConfiguration.get_solo()
    config.fiscal_lock_date = timezone.now().date()
    config.save()
    print(f"Set Fiscal Lock Date: {config.fiscal_lock_date}")
    
    past_date = timezone.now().date() - timedelta(days=5)
    
    # Try to create a backdated Invoice/Journal
    try:
        je_back = JournalEntry.objects.create(
            date=past_date,
            journal_id=1, # Assume ID 1 exists
            ref="BACKDATED-AUDIT",
            state='draft'
        )
        print(f"FAIL: Successfully created backdated entry for {je_back.date} (No Block).")
    except Exception as e:
        print(f"PASS: Blocked backdated entry: {e}")

    # Reset Lock Date for other tests?
    config.fiscal_lock_date = None
    config.save()

    # 3. Mandatory Field Enforcement
    print("\n[Test 3] Mandatory Field Enforcement")
    inv_invalid = Invoice(state='draft')
    try:
        inv_invalid.save()
        print("WARN: Validated save() without Customer (Allowed in Draft).")
        try:
            inv_invalid.action_invoice_post()
            print("FAIL: Posted Invoice without Customer!")
        except ValueError as e:
            print(f"PASS: Blocked Posting without Customer: {e}")
    except Exception as e:
        print(f"PASS: Save blocked: {e}")
        
    # 4. Tax Report Generation
    print("\n[Test 4] Tax Reports")
    from accounts.models import JournalItem
    tax_items = JournalItem.objects.filter(account__account_type__type='liability', label__icontains='GST')
    if tax_items.exists():
        print(f"PASS: Found {tax_items.count()} Tax-related Journal Items.")
    else:
        print("WARN: No Tax Data found to verify report generation.")

    # 5. Deletion Protection
    print("\n[Test 5] Deletion Protection")
    # Try delete posted invoice
    if inv.state == 'posted':
        try:
            inv.delete()
            print("FAIL: Deleted Posted Invoice!")
        except Exception as e:
            print(f"PASS: Prevented Deletion of Posted Invoice: {e}")
    else:
        print("SKIP: Invoice not posted.")

if __name__ == "__main__":
    audit_compliance()
