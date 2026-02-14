import os
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from sales.models import Invoice, InvoiceLine
from inventory.models import StockLocation
from accounts.models import Journal
from decimal import Decimal

def check_prerequisites():
    print("--- Checking Prerequisites ---")
    
    # 1. Internal Location
    loc = StockLocation.objects.filter(usage='internal').first()
    print(f"Internal Location: {loc.name if loc else 'MISSING'}")
    
    # 2. Sales Journal
    journal = Journal.objects.filter(type='sale').first()
    print(f"Sales Journal: {journal.name if journal else 'MISSING'}")
    
    # Check a draft invoice
    inv = Invoice.objects.filter(state='draft').last()
    if not inv:
        print("No Draft Invoice found to test.")
        return
        
    print(f"\n--- Testing Invoice: {inv.name} ---")
    print(f"Customer: {inv.customer.name}")
    
    # 3. Customer Accounts
    if inv.customer:
        rec_acc = inv.customer.property_account_receivable
        print(f"Customer Receivable Account: {rec_acc.name if rec_acc else 'MISSING'}")
    
    # 4. Product Accounts
    for line in inv.lines.all():
        prod = line.product
        inc_acc = prod.property_account_income
        print(f"Product {prod.name} Income Account: {inc_acc.name if inc_acc else 'MISSING'}")
        
    print("\n--- Attempting Confirm ---")
    try:
        inv.action_invoice_post()
        print(f"Success! State is now: {inv.state}")
    except Exception as e:
        print(f"FAILED with Error: {e}")

if __name__ == "__main__":
    check_prerequisites()
