from django.contrib import admin
from .models import AccountType, Account, Journal, JournalEntry, JournalItem, Tax

@admin.register(Tax)
class TaxAdmin(admin.ModelAdmin):
    list_display = ('name', 'type_tax_use', 'amount_type', 'amount', 'price_include', 'account')
    list_filter = ('type_tax_use', 'amount_type')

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
