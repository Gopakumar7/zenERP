import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from tenant_management.models import Tenant
from django.apps import apps
from core.models import TenantModel

def assign_default():
    # 1. Create Default Tenant
    default_tenant, created = Tenant.objects.get_or_create(
        tenant_id='default',
        defaults={'name': 'Default Tenant'}
    )
    if created:
        print("Created 'Default' tenant.")
    else:
        print("Using existing 'Default' tenant.")

    # 2. Iterate through all models and find those inheriting from TenantModel
    for model in apps.get_models():
        if issubclass(model, TenantModel) and not model._meta.abstract:
            # Update all records with null tenant to default tenant
            # We use .all_objects to bypass the TenantManager filter if it's already active
            count = model.all_objects.filter(tenant__isnull=True).update(tenant=default_tenant)
            if count > 0:
                print(f"Assigned {count} records in {model.__name__} to Default Tenant.")

    # 3. Update Users
    from access_control.models import User
    count = User.objects.filter(tenant__isnull=True).update(tenant=default_tenant)
    if count > 0:
        print(f"Assigned {count} users to Default Tenant.")

if __name__ == "__main__":
    assign_default()
