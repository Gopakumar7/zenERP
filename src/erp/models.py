from django.db import models
from django.contrib.auth.models import AbstractDisplayName
from django.contrib.auth.models import AbstractUser

class User(AbstractUser):
    employee_id = models.CharField(max_length=50, unique=True, null=True, blank=True)
    
    # Add related_name to avoid clashes with default User model if not swapping (but we are swapping)
    # However, AbstractUser already has groups and user_permissions.
    
    class Meta:
        db_table = 'users'

class Permission(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(null=True, blank=True)
    resource = models.CharField(max_length=50)
    action = models.CharField(max_length=50)

    class Meta:
        db_table = 'permissions'

    def __str__(self):
        return self.name

class Role(models.Model):
    name = models.CharField(max_length=100, unique=True)
    permissions = models.ManyToManyField(Permission, related_name='roles')
    users = models.ManyToManyField(User, related_name='roles')

    class Meta:
        db_table = 'roles'

    def __str__(self):
        return self.name
