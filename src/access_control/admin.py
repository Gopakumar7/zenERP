from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin, GroupAdmin
from django.contrib.auth.models import Group
from .models import User, Role, Permission, GroupProxy
from .forms import UserFullCreationForm, PermissionForm

admin.site.unregister(Group)

@admin.register(GroupProxy)
class GroupProxyAdmin(GroupAdmin):
    pass

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    # Use our custom form for the "Add User" page
    add_form = UserFullCreationForm
    
    # Define fieldsets for the "Add User" page to show all fields
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'password1', 'password2', 'employee_id', 'email', 'is_staff', 'is_active', 'groups', 'user_permissions')}
        ),
    )

    # Change view configuration (standard)
    list_display = ('username', 'employee_id', 'email', 'is_staff', 'is_active')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Additional Info', {'fields': ('employee_id',)}),
    )
    
    # Inject JavaScript
    class Media:
        js = ('access_control/js/user_admin.js',)

@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ('name',)
    filter_horizontal = ('permissions', 'users')

@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    form = PermissionForm
    list_display = ('name', 'resource', 'action')
    list_filter = ('resource', 'action')
