from django.contrib import admin
from .models import User, Role, Permission, GroupProxy
from django.contrib.auth.models import Group
from django.contrib.auth.admin import GroupAdmin

# Unregister default Group from 'Authentication and Authorization'
admin.site.unregister(Group)

@admin.register(GroupProxy)
class GroupProxyAdmin(GroupAdmin):
    pass

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('username', 'employee_id', 'email', 'is_staff', 'is_active')

@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ('name',)
    filter_horizontal = ('permissions', 'users')

@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ('name', 'resource', 'action')
    list_filter = ('resource', 'action')
