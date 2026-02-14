import os
import django
import sys
from django.db.models import Sum

# Setup Django Environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from sales.models import Invoice
from accounts.models import Account, JournalItem, AccountType

def forensic_audit():
    print("=== Accountant Forensic Audit - P&L Issue ===")
    
    # 1. Find the last Invoice
    inv = Invoice.objects.order_by('-id').first()
    if not inv:
        print("No Invoices found.")
        return
        
    print(f"Examining Invoice: {inv.name} (ID: {inv.id})")
    print(f"State: {inv.state}")
    
    if inv.state != 'posted' and inv.state != 'paid':
        print("CRITICAL: Invoice is NOT POSTED. P&L only includes Posted entries.")
        return

    # 2. Check Journal Entry
    print("\n--- Searching for Journal Entry ---")
    
    # Try exact match
    items = JournalItem.objects.filter(entry__ref=inv.name)
    
    if not items.exists():
        print(f" > No Items found with ref='{inv.name}'.")
        print(" > Listing recent Journal Entries to find a match:")
        
        from accounts.models import JournalEntry
        recent_entries = JournalEntry.objects.order_by('-id')[:5]
        for je in recent_entries:
            print(f"   ID: {je.id} | Name: {je.name} | Ref: '{je.ref}' | State: {je.state} | Date: {je.date}")
            
        print("\n > If the Invoice is 'Posted' but no Entry exists, Data Integrity is broken.")
        return
        
    print(f"\nJournal Entry Items ({items.count()}):")
    
    income_impact = 0
    
    for item in items:
        # Check Account Type
        acct = item.account
        acct_type = acct.account_type.type
        
        c = item.credit
        d = item.debit
        
        is_income = (acct_type == 'income')
        status = " [P&L INCOME]" if is_income else " [Ignored by P&L]"
        
        print(f" - {acct.code} {acct.name}: Credit {c} | Debit {d} | Type: '{acct_type}'{status}")
        
        if is_income:
            income_impact += c - d

    print(f"\nCalculated P&L Impact from this Invoice: {income_impact}")
    
    # 3. Simulate P&L Query
    print("\n--- Verifying Global P&L Query ---")
    income_accounts = Account.objects.filter(account_type__type='income')
    print(f"Total Income Accounts defined: {income_accounts.count()}")
    
    total_income = 0
    for acct in income_accounts:
        val = JournalItem.objects.filter(account=acct, entry__state='posted').aggregate(Sum('credit'), Sum('debit'))
        net = (val['credit__sum'] or 0) - (val['debit__sum'] or 0)
        if net != 0:
            print(f" > Account {acct.name} has balance: {net}")
            total_income += net
            
    print(f"Total P&L Income reported: {total_income}")

if __name__ == '__main__':
    forensic_audit()
