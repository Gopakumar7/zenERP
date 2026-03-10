from django.contrib import admin
from .models import (
    Product, ProductPrice, ProductAccount, ProductLot,
    Warehouse, WarehouseStock, InventoryTransaction,
    JournalEntry, JournalLine
)

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('product_code', 'product_name', 'product_type', 'status')
    search_fields = ('product_code', 'product_name')

@admin.register(ProductLot)
class ProductLotAdmin(admin.ModelAdmin):
    list_display = ('lot_number', 'product', 'purchase_cost', 'manufacture_date')
    search_fields = ('lot_number', 'product__product_name')

@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ('warehouse_name', 'location')

@admin.register(WarehouseStock)
class WarehouseStockAdmin(admin.ModelAdmin):
    list_display = ('warehouse', 'product', 'lot', 'quantity_on_hand', 'available_quantity')
    list_filter = ('warehouse', 'product')

@admin.register(InventoryTransaction)
class InventoryTransactionAdmin(admin.ModelAdmin):
    list_display = ('product', 'transaction_type', 'quantity', 'transaction_date')
    list_filter = ('transaction_type', 'product')

@admin.register(JournalEntry)
class JournalEntryAdmin(admin.ModelAdmin):
    list_display = ('journal_date', 'reference_type', 'reference_id', 'description')

admin.site.register(ProductPrice)
admin.site.register(ProductAccount)
admin.site.register(JournalLine)
