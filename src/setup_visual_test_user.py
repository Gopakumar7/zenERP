import os
import django
import sys
from django.contrib.auth import get_user_model

# Setup Django Environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

def setup_test_environment():
    User = get_user_model()
    
    # 1. Ensure Superuser exists
    username = 'admin'
    email = 'admin@example.com'
    password = 'admin'
    
    if not User.objects.filter(username=username).exists():
        print(f"Creating superuser {username}...")
        User.objects.create_superuser(username, email, password)
    else:
        print(f"Superuser {username} already exists.")
        user = User.objects.get(username=username)
        user.set_password(password)
        user.save()

    # 2. Seed Master Data
    from seed_test_data import seed_everything
    print("Seeding master data...")
    seed_everything()

    # 3. Seed Initial Stock for storable products (so invoice posting works)
    from inventory.models import Product, StockQuant, StockLocation
    stock_loc = StockLocation.objects.filter(usage='internal').first()
    if stock_loc:
        storable_products = Product.objects.filter(type='product')
        print("Seeding initial stock for storable products...")
        for product in storable_products:
            quant, created = StockQuant.objects.get_or_create(
                product=product,
                location=stock_loc,
                defaults={'quantity': 0}
            )
            if quant.quantity < 50:
                quant.quantity = 50  # Ensure enough stock for testing
                quant.save()
                print(f"  Stock for '{product.name}': set to {quant.quantity}")
            else:
                print(f"  Stock for '{product.name}': already {quant.quantity} (skipped)")
    else:
        print("WARNING: No internal stock location found. Run migrations and seed data first.")

    # 4. Ensure ALL products have required accounting links (fix any old products too)
    from accounts.models import Account
    from inventory.models import Product as Prod
    acc_income = Account.objects.filter(code='400000').first()
    acc_cogs   = Account.objects.filter(code='600000').first()
    acc_stock  = Account.objects.filter(code='100100').first()
    acc_stock_in = Account.objects.filter(code='200100').first()

    if acc_income and acc_cogs:
        patched = 0
        for product in Prod.objects.all():
            changed = False
            if not product.property_account_income and acc_income:
                product.property_account_income = acc_income; changed = True
            if not product.property_account_expense and acc_cogs:
                product.property_account_expense = acc_cogs; changed = True
            if not product.property_account_stock and acc_stock:
                product.property_account_stock = acc_stock; changed = True
            if not product.property_account_stock_in and acc_stock_in:
                product.property_account_stock_in = acc_stock_in; changed = True
            if not product.property_account_stock_out and acc_stock:
                product.property_account_stock_out = acc_stock; changed = True
            if changed:
                product.save(); patched += 1
        print(f"Patched accounting links for {patched} product(s).")

    print("\n--- Test Environment Setup Complete ---")
    print(f"Login: {username} / {password}")

if __name__ == "__main__":
    setup_test_environment()
