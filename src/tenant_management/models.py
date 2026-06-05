from django.db import models

class Tenant(models.Model):
    name = models.CharField(max_length=255)
    tenant_id = models.SlugField(unique=True, help_text="Unique identifier for the tenant (e.g. 'acme', 'globex')")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.tenant_id})"

    class Meta:
        db_table = 'tenants'
