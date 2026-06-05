import os
import sys
import django

sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from tenant_management.models import Tenant
from access_control.models import User
from sales.models import Customer
from inventory.models import Product

print("--- Tenants ---")
for t in Tenant.objects.all():
    print(f"Tenant: id={t.id}, name={t.name}, slug={t.tenant_id}")

print("\n--- Users ---")
for u in User.objects.all():
    print(f"User: username={u.username}, tenant={u.tenant}")

print("\n--- Customers ---")
print("With default manager:")
for c in Customer.objects.all():
    print(f"Customer: name={c.name}, tenant={c.tenant}")
print("All objects:")
for c in Customer.all_objects.all():
    print(f"Customer: name={c.name}, tenant={c.tenant}")

print("\n--- Products ---")
print("With default manager:")
for p in Product.objects.all():
    print(f"Product: name={p.name}, tenant={p.tenant}")
print("All objects:")
for p in Product.all_objects.all():
    print(f"Product: name={p.name}, tenant={p.tenant}")
