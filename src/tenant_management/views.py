from django.shortcuts import render, redirect
from django.contrib.auth.decorators import user_passes_test
from django.contrib import messages
from .models import Tenant
from access_control.models import User

@user_passes_test(lambda u: u.is_superuser)
def create_tenant_view(request):
    if request.method == 'POST':
        tenant_name = request.POST.get('tenant_name')
        tenant_id = request.POST.get('tenant_id')
        admin_username = request.POST.get('admin_username')
        admin_email = request.POST.get('admin_email')
        admin_password = request.POST.get('admin_password')

        if not all([tenant_name, tenant_id, admin_username, admin_password]):
            messages.error(request, "All fields are required.")
        elif Tenant.objects.filter(tenant_id=tenant_id).exists():
            messages.error(request, f"Tenant ID '{tenant_id}' already exists.")
        elif User.objects.filter(username=admin_username).exists():
            messages.error(request, f"Username '{admin_username}' already exists.")
        else:
            try:
                # Create Tenant
                tenant = Tenant.objects.create(name=tenant_name, tenant_id=tenant_id)
                
                # Create Tenant Admin User
                user = User.objects.create_user(
                    username=admin_username,
                    email=admin_email,
                    password=admin_password,
                    tenant=tenant,
                    is_staff=True # Allow them to access admin
                )
                
                messages.success(request, f"Tenant '{tenant_name}' created successfully with admin '{admin_username}'.")
                return redirect('admin:tenant_management_tenant_changelist')
            except Exception as e:
                messages.error(request, f"Error creating tenant: {str(e)}")

    return render(request, 'tenant_management/create_tenant.html')
