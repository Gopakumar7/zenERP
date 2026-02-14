import os
import django
import sys
from django.db import transaction

# Setup Django Environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from sales.models import Invoice
from accounts.models import JournalEntry

def repair_invoices():
    print("=== Repairing Invoices with Missing Accounting ===\n")
    
    # Find candidates
    # Invoice Posted/Paid but no Journal Entry with ref=INV Name
    candidates = Invoice.objects.filter(state__in=['posted', 'paid'])
    
    for inv in candidates:
        # Check JE
        je = JournalEntry.objects.filter(ref=inv.name).first()
        if not je:
            print(f"Found Broken Invoice: {inv.name} (State: {inv.state})")
            
            original_state = inv.state
            
            try:
                with transaction.atomic():
                    # 1. Reset to Draft
                    print(" > Resetting to Draft...")
                    inv.state = 'draft'
                    inv.save()
                    
                    # 2. Post
                    print(" > Re-posting...")
                    inv.action_invoice_post()
                    
                    # 3. Restore State if Paid
                    if original_state == 'paid':
                        print(" > Restoring 'Paid' state...")
                        inv.state = 'paid'
                        inv.save()
                        # Note: We are not recreating the Payment record here, assuming it might exist or user handled it.
                        # But accounting for the Invoice itself (Revenue) is now fixed.
                        
                print(" > FIXED.")
                
            except Exception as e:
                print(f" > FAILED to fix: {e}")
                import traceback
                traceback.print_exc()

if __name__ == '__main__':
    repair_invoices()
