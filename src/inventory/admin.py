from django.contrib import admin
from .models import Product, StockLocation, StockMove, StockQuant, Uom, ProductSupplierInfo

@admin.register(Uom)
class UomAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'ratio')
    search_fields = ('name',)

class ProductSupplierInfoInline(admin.TabularInline):
    model = ProductSupplierInfo
    template = 'admin/edit_inline/erp_tabular.html'
    extra = 0
    fields = ('vendor', 'uom', 'price', 'last_updated')
    readonly_fields = ('last_updated',)
    autocomplete_fields = ('vendor', 'uom')

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'list_price', 'standard_price', 'minimum_cost', 'uom', 'type')
    search_fields = ('name', 'category')
    list_filter = ('type', 'category')
    inlines = [ProductSupplierInfoInline]

@admin.register(StockLocation)
class LocationAdmin(admin.ModelAdmin):
    list_display = ('name', 'usage', 'parent')

@admin.register(StockMove)
class StockMoveAdmin(admin.ModelAdmin):
    list_display = ('name', 'date', 'product', 'quantity', 'location', 'location_dest', 'state')
    list_filter = ('state', 'location')
    actions = ['action_process']
    
    def action_process(self, request, queryset):
        for move in queryset:
            move.process()
    action_process.short_description = "Process selected moves"

@admin.register(StockQuant)
class StockQuantAdmin(admin.ModelAdmin):
    list_display = ('product', 'location', 'quantity', 'uom', 'display_quantity')
    list_filter = ('location',)
    list_editable = ('quantity', 'uom')

    def display_quantity(self, obj):
        # Allow checking "9.5 Cartons" if product has UoM
        if obj.product.uom and obj.product.uom.ratio > 1:
            qty_uom = obj.quantity / obj.product.uom.ratio
            return f"{qty_uom:.2f} {obj.product.uom.name}"
        return f"{obj.quantity:.2f} {obj.product.uom.name if obj.product.uom else 'Units'}"
    display_quantity.short_description = "In Product UoM"

from .models import ReorderingRule

@admin.register(ReorderingRule)
class ReorderingRuleAdmin(admin.ModelAdmin):
    list_display = ('product', 'location', 'min_qty', 'max_qty', 'active')
    list_filter = ('active', 'location')
