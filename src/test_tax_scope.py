import os
import django
import sys
from django.db.models import Q

# Setup Django Environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import CompanyConfiguration
from accounts.models import Tax
from accounts.admin import TaxAdmin
from django.contrib.admin.sites import AdminSite

class MockRequest:
    pass

def verify_scope():
    print("=== Verifying Tax Scope Filtering ===")
    
    # Get Config
    config = CompanyConfiguration.get_solo()
    site = AdminSite()
    admin_inst = TaxAdmin(Tax, site)
    request = MockRequest()
    
    # 1. Test ZATKA Scope
    print("\n[Test 1] Setting System to ZATKA")
    config.tax_name = 'ZATKA'
    config.save()
    
    # Simulate Autocomplete Search (Empty Term)
    qs, distinct = admin_inst.get_search_results(request, Tax.objects.all(), "")
    
    # Check results
    names = [t.name for t in qs]
    print(f"Visible Taxes: {names}")
    
    # Verify
    has_zatka = any("ZATKA" in name for name in names)
    has_gst = any("GST" in name for name in names)
    
    if has_zatka and not has_gst:
        print("PASS: ZATKA taxes shown, GST taxes hidden.")
    else:
        print(f"FAIL: ZATKA={has_zatka}, GST={has_gst}")

    # 2. Test GST Scope
    print("\n[Test 2] Setting System to GST")
    config.tax_name = 'GST'
    config.save()
    
    qs, distinct = admin_inst.get_search_results(request, Tax.objects.all(), "")
    names = [t.name for t in qs]
    print(f"Visible Taxes: {names}")
    
    has_zatka = any("ZATKA" in name for name in names)
    has_gst = any("GST" in name for name in names)
    
    if has_gst and not has_zatka:
        print("PASS: GST taxes shown, ZATKA taxes hidden.")
    else:
        print(f"FAIL: GST={has_gst}, ZATKA={has_zatka}")

    # 3. Test Global/VAT (if any exist without scope)
    # My seed script ensures all have scopes now, except maybe some old ones?
    # Let's create a global tax
    print("\n[Test 3] Global Tax Visibility")
    global_tax = Tax.objects.create(name="Global Tax", amount=1, tax_scope=None)
    
    qs, distinct = admin_inst.get_search_results(request, Tax.objects.all(), "")
    names = [t.name for t in qs]
    print(f"Visible Taxes (GST Mode): {names}")
    
    if "Global Tax" in names:
        print("PASS: Global Tax is visible in GST Mode.")
    else:
        print("FAIL: Global Tax is hidden.")
        
    global_tax.delete()

if __name__ == '__main__':
    verify_scope()
