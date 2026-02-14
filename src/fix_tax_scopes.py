import os
import django
import sys

# Setup Django Environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import Tax

def fix_scopes():
    print("Fixing Tax Scopes...")
    
    taxes = Tax.objects.all()
    count = 0
    for tax in taxes:
        changed = False
        name_upper = tax.name.upper()
        
        # Heuristic rules
        if 'GST' in name_upper and tax.tax_scope != 'GST':
            tax.tax_scope = 'GST'
            changed = True
        elif 'ZATKA' in name_upper and tax.tax_scope != 'ZATKA':
            tax.tax_scope = 'ZATKA'
            changed = True
        elif 'VAT' in name_upper and tax.tax_scope != 'VAT':
            tax.tax_scope = 'VAT'
            changed = True
            
        if changed:
            tax.save()
            print(f"Updated {tax.name} -> {tax.tax_scope}")
            count += 1
            
    print(f"Fixed {count} taxes.")

if __name__ == '__main__':
    fix_scopes()
