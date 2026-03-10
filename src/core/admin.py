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
        ('Default Product Accounts', {
            'fields': ('default_account_income', 'default_account_expense', 'default_account_stock', 'default_account_stock_in', 'default_account_stock_out')
        }),
    )
    autocomplete_fields = ['default_sale_tax', 'default_purchase_tax', 'default_account_income', 'default_account_expense', 'default_account_stock', 'default_account_stock_in', 'default_account_stock_out']
    change_form_template = 'admin/core/companyconfiguration/change_form.html'
