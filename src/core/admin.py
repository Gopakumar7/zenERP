from django.contrib import admin
from .models import CompanyConfiguration

@admin.register(CompanyConfiguration)
class CompanyConfigurationAdmin(admin.ModelAdmin):
    list_display = ('company_name', 'currency_code', 'is_active')
    list_filter = ('is_active',)

    fieldsets = (
        ('General', {
            'fields': ('company_name', 'is_active', 'time_zone')
        }),
        ('Financial Settings', {
            'fields': ('currency_code', 'tax_name', 'tax_percentage', 'default_sale_tax', 'default_purchase_tax')
        }),
    )
    autocomplete_fields = ['default_sale_tax', 'default_purchase_tax']
    change_form_template = 'admin/core/companyconfiguration/change_form.html'
