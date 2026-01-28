from django.contrib import admin
from .models import CompanyConfiguration

@admin.register(CompanyConfiguration)
class CompanyConfigurationAdmin(admin.ModelAdmin):
    # Singleton check: remove add button if instance exists
    def has_add_permission(self, request):
        return not CompanyConfiguration.objects.exists()

    fieldsets = (
        ('General', {
            'fields': ('company_name', 'time_zone')
        }),
        ('Financial Settings', {
            'fields': ('currency_code', 'tax_name', 'tax_percentage')
        }),
    )
