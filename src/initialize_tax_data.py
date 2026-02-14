import os
import django
import sys

# Setup Django Environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import Tax
from core.models import CompanyConfiguration

def seed_taxes():
    print("Seeding Taxes...")
    
    # 1. ZATKA (Saudi Arabia)
    # 15% Standard
    tax_zatka_15, created = Tax.objects.get_or_create(
        name="ZATKA 15% (Standard)",
        defaults={
            'type_tax_use': 'sale',
            'amount_type': 'percent',
            'amount': 15.0,
            'price_include': False,
            'tax_scope': 'ZATKA'
        }
    )
    if created:
        print("Created ZATKA 15%")
    else:
        # Ensure scope is set if existing
        if tax_zatka_15.tax_scope != 'ZATKA':
            tax_zatka_15.tax_scope = 'ZATKA'
            tax_zatka_15.save()
            print("Updated ZATKA 15% scope")

    # 2. GST (India)
    gst_rates = [5, 12, 18, 28]
    for rate in gst_rates:
        name = f"GST {rate}%"
        tax_gst, created = Tax.objects.get_or_create(
            name=name,
            defaults={
                'type_tax_use': 'sale',
                'amount_type': 'percent',
                'amount': float(rate),
                'price_include': False, # Usually Excl
                'tax_scope': 'GST'
            }
        )
        if created:
            print(f"Created {name}")
        else:
            if tax_gst.tax_scope != 'GST':
                tax_gst.tax_scope = 'GST'
                tax_gst.save()
                print(f"Updated {name} scope")
                
    # 3. VAT (Default)
    tax_vat, created = Tax.objects.get_or_create(
        name="VAT 5%",
        defaults={
            'type_tax_use': 'sale',
            'amount_type': 'percent',
            'amount': 5.0,
            'price_include': False,
            'tax_scope': 'VAT'
        }
    )
    if not created and tax_vat.tax_scope != 'VAT':
         tax_vat.tax_scope = 'VAT'
         tax_vat.save()

    print("--- Tax Seeding Complete ---")

def set_config_zatka():
    print("Setting Active Config to ZATKA...")
    config = CompanyConfiguration.get_solo()
    config.tax_name = 'ZATKA'
    config.save()
    print(f"Config updated: {config.tax_name}")

if __name__ == '__main__':
    seed_taxes()
    # set_config_zatka() # Optional: Let user choose yourself
