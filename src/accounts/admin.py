from django.contrib import admin
from .models import AccountType, Account, Journal, JournalEntry, JournalItem, Tax

@admin.register(Tax)
class TaxAdmin(admin.ModelAdmin):
    list_display = ('name', 'type_tax_use', 'tax_scope', 'amount', 'amount_type', 'price_include', 'account')
    list_filter = ('type_tax_use', 'amount_type', 'tax_scope')
    search_fields = ('name', 'tax_scope')

    def get_search_results(self, request, queryset, search_term):
        queryset, use_distinct = super().get_search_results(request, queryset, search_term)
        
        # Filter by active Company Scope
        try:
            from core.models import CompanyConfiguration
            from django.db.models import Q
            config = CompanyConfiguration.get_solo()
            if config and config.tax_name:
                # Show taxes matching the scope OR global taxes (No Scope)
                queryset = queryset.filter(Q(tax_scope=config.tax_name) | Q(tax_scope__isnull=True) | Q(tax_scope=''))
        except ImportError:
            pass # Core might not be ready
        except Exception:
            pass
            
        return queryset, use_distinct

@admin.register(AccountType)
class AccountTypeAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'type')

@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'account_type', 'reconcile')
    list_filter = ('account_type__type',)
    search_fields = ('code', 'name')

@admin.register(Journal)
class JournalAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'type')

class JournalItemInline(admin.TabularInline):
    model = JournalItem
    extra = 2

@admin.register(JournalEntry)
class JournalEntryAdmin(admin.ModelAdmin):
    list_display = ('name', 'date', 'journal', 'ref', 'state')
    list_filter = ('journal', 'state')
    inlines = [JournalItemInline]
