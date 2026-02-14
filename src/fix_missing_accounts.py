import os
import django
import sys

# Setup Django Environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from inventory.models import Product
from accounts.models import Tax, Account
from sales.models import Invoice

def fix_config():
    print("=== Fixing Configuration Gaps ===\n")
    
    # 1. Get Accounts
    try:
        acc_sales = Account.objects.get(code='400000') # Standard Sales
        acc_tax_out = Account.objects.get(code='220000') # Tax Payable
    except Account.DoesNotExist:
        # Fallback search
        acc_sales = Account.objects.filter(account_type__type='income').first()
        acc_tax_out = Account.objects.filter(account_type__type='liability').first()
        
        if not acc_sales or not acc_tax_out:
            print("CRITICAL: Basic Accounts (Sales/Tax) missing in DB. Cannot fix.")
            return

    print(f"Using Sales Account: {acc_sales.name}")
    print(f"Using Tax Account: {acc_tax_out.name}")

    # 2. Fix Products
    products = Product.objects.filter(property_account_income__isnull=True)
    print(f"\nFound {products.count()} Products with missing Income Account.")
    for p in products:
        print(f" - Fixing Product: {p.name}")
        p.property_account_income = acc_sales
        p.save()
        
    # 3. Fix Taxes
    taxes = Tax.objects.filter(account__isnull=True)
    print(f"\nFound {taxes.count()} Taxes with missing Account.")
    for t in taxes:
        print(f" - Fixing Tax: {t.name}")
        t.account = acc_tax_out
        t.save()
        
    print("\nConfiguration Repair Complete.")

if __name__ == '__main__':
    fix_config()
