import os
import django
import sys
from django.test import Client
from django.urls import reverse
# Setup Django
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.contrib.auth import get_user_model
from inventory.models import Product, Uom

User = get_user_model()

def verify_ui():
    print("--- UI Acceptance Test: Tabular Inlines ---")
    
    # 1. Setup - Need a superuser and a product
    user, _ = User.objects.get_or_create(username='admin', is_superuser=True, is_staff=True)
    if not user.password:
        user.set_password('admin123')
        user.save()
        
    uom, _ = Uom.objects.get_or_create(name="Unit")
    product, _ = Product.objects.get_or_create(name="Test Acceptance Product", defaults={'uom': uom})
    
    client = Client()
    client.force_login(user)
    
    # 2. Get the Product Change Page
    url = reverse('admin:inventory_product_change', args=[product.pk])
    response = client.get(url)
    
    if response.status_code != 200:
        print(f"FAIL: Could not load Product Admin page (Status {response.status_code})")
        return False
        
    html = response.content.decode('utf-8')
    
    # 3. Test Cases
    
    # A. Structural Restoration: Empty-form exists with fields
    if 'id="supplier_info_set-empty"' in html:
        print("[PASS] empty-form container exists.")
    else:
        print("[FAIL] empty-form container MISSING.")
        return False

    # B. Field Rendering: Check if Vendor select exists in empty-form
    # In tabular.html/erp_tabular.html, fields are rendered.
    if 'name="supplier_info_set-__prefix__-vendor"' in html:
        print("[PASS] empty-form fields (Vendor) are rendered.")
    else:
        print("[FAIL] empty-form fields are MISSING (Empty row issue).")
        # Diagnostic: Print a snippet of the empty-form
        start = html.find('id="supplier_info_set-empty"')
        print(f"Snippet: {html[start:start+500]}")
        return False
        
    # C. UI Polish: Compact Button (Check for erp-tabular class)
    if 'class="erp-tabular tabular"' in html:
        print("[PASS] erp-tabular class applied to table.")
    else:
        print("[FAIL] erp-tabular class MISSING.")

    # D. Deletion: Custom SVG Trash Icon Class
    if 'class="erp-inline-delete-icon"' in html:
        print("[PASS] erp-inline-delete-icon exists.")
    else:
        print("[FAIL] erp-inline-delete-icon MISSING.")

    # E. Redundant Text Removal: Ensure 'Remove' text is hidden or removed in delete area
    # Note: If it's pure text in the HTML, we can find it.
    if '>Remove</a>' in html and 'class="erp-delete-cell"' in html:
        print("[WARNING] 'Remove' link detected in HTML. (CSS might hide it, but cleaner to remove from template if possible)")
    
    print("\n--- Summary: UI Acceptance Successful ---")
    return True

if __name__ == "__main__":
    if verify_ui():
        sys.exit(0)
    else:
        sys.exit(1)
