import os
import django
import sys

# Setup Django Environment
sys.path.append('src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import Sequence

def create_sequences():
    sequences = [
        {'code': 'sale.order', 'name': 'Sales Order', 'prefix': 'SO/%(year)s/'},
        {'code': 'purchase.order', 'name': 'Purchase Order', 'prefix': 'PO/%(year)s/'},
        {'code': 'account.invoice', 'name': 'Customer Invoice', 'prefix': 'INV/%(year)s/'},
        {'code': 'account.credit_note', 'name': 'Credit Note', 'prefix': 'CN/%(year)s/'},
    ]
    
    print("Seeding Sequences...")
    for seq in sequences:
        obj, created = Sequence.objects.get_or_create(
            code=seq['code'],
            defaults={
                'name': seq['name'],
                'prefix': seq['prefix'],
                'next_number': 1
            }
        )
        if created:
            print(f"Created {seq['name']}")
        else:
            print(f"Exists {seq['name']}")

if __name__ == '__main__':
    try:
        create_sequences()
    except Exception as e:
        print(f"Error: {e}")
