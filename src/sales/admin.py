from django.contrib import admin
from django.db import models
from django.forms import DateInput, NumberInput
from django.shortcuts import redirect, get_object_or_404, render
from django.contrib import messages
from django.http import HttpResponse
from django.utils import timezone
from django.utils.html import linebreaks
import json

from .models import SaleOrder, SaleOrderLine, Invoice, InvoiceLine, Customer
from core.models import CompanyConfiguration
from accounts.models import Tax

def format_currency(value):
    config = CompanyConfiguration.get_solo()
    if value is None: return ""
    return f"{config.currency_symbol} {value:,.2f}"

# --- Inlines ---
class OrderLineInline(admin.TabularInline):
    model = SaleOrderLine
    template = 'admin/edit_inline/erp_tabular.html'
    extra = 0
    min_num = 1
    fields = ('product', 'quantity', 'uom', 'price_unit', 'discount', 'taxes', 'price_total')
    readonly_fields = ()
    autocomplete_fields = ['product', 'taxes']

    def formfield_for_dbfield(self, db_field, **kwargs):
        if db_field.name == 'quantity':
            kwargs['widget'] = NumberInput(attrs={'step': '1', 'style': 'width: 80px;'})
        return super().formfield_for_dbfield(db_field, **kwargs)

    # display_subtotal removed
    # display_subtotal.short_description = 'Subtotal'

    def has_add_permission(self, request, obj):
        if obj and obj.state not in ['draft', 'sent']: return False
        return super().has_add_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        if obj and obj.state not in ['draft', 'sent']: return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj and obj.state not in ['draft', 'sent']: return False
        return super().has_delete_permission(request, obj)

class InvoiceLineInline(admin.TabularInline):
    model = InvoiceLine
    template = 'admin/edit_inline/erp_tabular.html'
    extra = 0
    min_num = 1
    fields = ('product', 'quantity', 'uom', 'price_unit', 'discount', 'taxes', 'price_tax', 'price_total')
    readonly_fields = ('price_tax',)
    autocomplete_fields = ['product', 'taxes']

    def formfield_for_dbfield(self, db_field, **kwargs):
        if db_field.name == 'quantity':
            kwargs['widget'] = NumberInput(attrs={'step': '1', 'style': 'width: 80px;'})
        return super().formfield_for_dbfield(db_field, **kwargs)

    def has_add_permission(self, request, obj):
        if obj and obj.state != 'draft': return False
        return super().has_add_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        if obj and obj.state != 'draft': return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj and obj.state != 'draft': return False
        return super().has_delete_permission(request, obj)

# --- Admins ---
@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('name', 'customer_code', 'phone', 'email', 'customer_type', 'credit_limit')
    search_fields = ('name', 'customer_code', 'phone', 'email', 'tax_number') # Ensuring VAT search active
    list_filter = ('customer_type',)
    readonly_fields = ('customer_code',)
    
    fieldsets = (
        (None, {
            'fields': ('customer_code', 'name', 'phone', 'email', 'tax_number', 'customer_type', 'credit_limit', 'credit_days')
        }),
        ('Shipping Address', {
            'fields': ('address_line1', 'city', 'state', 'country', 'postal_code', 'billing_same_as_shipping')
        }),
        ('Billing Address', {
            'fields': ('billing_address_line1', 'billing_city', 'billing_state', 'billing_country', 'billing_postal_code'),
            'classes': ('billing-address-section',),
        }),
        ('Accounting', {
            'fields': ('property_account_receivable', 'property_account_payable'),
            'classes': ('collapse',),
        }),
    )

    class Media:
        js = ('sales/js/customer_admin.js',)

@admin.register(SaleOrder)
class SaleOrderAdmin(admin.ModelAdmin):
    list_display = ('name', 'customer', 'date_order', 'display_amount_total', 'state')
    inlines = [OrderLineInline]
    readonly_fields = ('name', 'display_amount_total', 'state', 'date_order')
    change_form_template = 'admin/sales/saleorder/change_form.html'
    
    fieldsets = (
        ("Customer Details", {
            'fields': (
                ('customer', 'customer_name'),
                ('customer_phone', 'validity_date'),
                'customer_address',
            )
        }),
        ("Order Details", {
             'fields': (
                 ('payment_method', 'date_order', 'state'),
             )
        }),
    )

    class Media:
        js = ('sales/js/sales_order_admin_v2.js',)
        css = {'all': ('sales/css/sales_admin_v2.css',)}

    autocomplete_fields = ['customer']

    def display_amount_total(self, obj):
        return format_currency(obj.amount_total)
    display_amount_total.short_description = 'Total'

    def render_change_form(self, request, context, add=False, change=False, form_url='', obj=None):
        taxes = Tax.objects.filter(type_tax_use='sale').values('id', 'amount', 'amount_type', 'price_include')
        tax_dict = {str(t['id']): {'amount': float(t['amount']), 'type': t['amount_type'], 'price_include': t['price_include']} for t in taxes}
        config = CompanyConfiguration.get_solo()
        context['erp_default_tax_id'] = config.default_sale_tax_id
        context['erp_tax_data'] = json.dumps(tax_dict)
        return super().render_change_form(request, context, add, change, form_url, obj)

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.state not in ['draft', 'sent']:
            return [f.name for f in self.model._meta.fields]
        return self.readonly_fields

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        initial['validity_date'] = timezone.now().date()
        return initial

    def get_urls(self):
        urls = super().get_urls()
        from django.urls import path
        return [path('<int:object_id>/action/<str:action>/', self.admin_site.admin_view(self.process_action), name='saleorder-action')] + urls

    def process_action(self, request, object_id, action):
        obj = self.get_object(request, object_id)
        if not obj: return redirect('admin:sales_saleorder_changelist')
        if action == 'confirm':
            obj.action_confirm()
            messages.success(request, f"Order {obj.name} Confirmed.")
        elif action == 'pay':
            obj.state = 'paid'
            obj.save()
            messages.success(request, f"Order {obj.name} Paid.")
        elif action == 'print':
            return render(request, 'sales/saleorder_print.html', {'order': obj})
        elif action == 'send_email':
            # Placeholder for Email Logic
            obj.state = 'sent'
            obj.sent_date = timezone.now()
            obj.save()
            recipient = obj.customer.name if obj.customer else obj.customer_name
            messages.success(request, f"Email sent to {recipient} (Simulation). Quotation marked as Sent.")
            # In real app: send_mail(...)
            return redirect('admin:sales_saleorder_change', object_id)
        elif action == 'cancel':
             obj.state = 'cancel'
             obj.save()
             messages.warning(request, f"Order {obj.name} Cancelled.")
        return redirect('admin:sales_saleorder_change', object_id)

@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    formfield_overrides = {models.DateField: {'widget': DateInput(attrs={'type': 'date'})},}
    list_display = ('name', 'customer', 'date_invoice', 'display_amount_total', 'state')
    inlines = [InvoiceLineInline]
    readonly_fields = ('name', 'state', 'amount_total', 'date_invoice')
    actions = ['create_purchase_request']

    class Media:
        js = ('sales/js/sales_order_admin_v2.js',)
        css = {'all': ('sales/css/sales_admin_v2.css',)}

    def render_change_form(self, request, context, add=False, change=False, form_url='', obj=None):
        taxes = Tax.objects.filter(type_tax_use='sale').values('id', 'amount', 'amount_type', 'price_include')
        tax_dict = {str(t['id']): {'amount': float(t['amount']), 'type': t['amount_type'], 'price_include': t['price_include']} for t in taxes}
        config = CompanyConfiguration.get_solo()
        context['erp_default_tax_id'] = config.default_sale_tax_id
        context['erp_tax_data'] = json.dumps(tax_dict)
        context['erp_currency_symbol'] = config.currency_symbol
        return super().render_change_form(request, context, add=add, change=change, form_url=form_url, obj=obj)

    def create_purchase_request(self, request, queryset):
        from purchase.models import PurchaseRequest, PurchaseRequestLine, Vendor
        from inventory.models import StockQuant, ReorderingRule
        from django.db.models import Sum
        from decimal import Decimal
        
        created_count = 0
        
        for invoice in queryset:
            # Group needs by Vendor
            # Vendor -> [ (Product, Qty) ]
            needs_by_vendor = {}
            
            for line in invoice.lines.all():
                # if line.product.type != 'product': continue # Allow consu/service
                
                # 1. Calculate Shortage
                # Stock Count (Internal)
                stock_qty = StockQuant.objects.filter(
                    product=line.product, 
                    location__usage='internal'
                ).aggregate(Sum('quantity'))['quantity__sum'] or Decimal('0.0')
                
                qty_needed = line.quantity
                qty_to_order = qty_needed - stock_qty
                
                if qty_to_order > 0:
                     # 2. Find Vendor
                     # Try ReorderingRule first
                     rule = ReorderingRule.objects.filter(product=line.product, vendor__isnull=False).first()
                     vendor = rule.vendor if rule else Vendor.objects.first()
                     
                     if not vendor:
                         self.message_user(request, f"Skipping {line.product.name}: No Vendor found/defined.", level='warning')
                         continue
                         
                     if vendor not in needs_by_vendor:
                         needs_by_vendor[vendor] = []
                     needs_by_vendor[vendor].append( (line.product, qty_to_order) )
            
            # 3. Create Requests
            for vendor, items in needs_by_vendor.items():
                 pr = PurchaseRequest.objects.create(
                     vendor=vendor,
                     vendor_reference=f"From Invoice {invoice.name}",
                     date_request=timezone.now(),
                     state='draft'
                 )
                 for product, qty in items:
                      # Check if line exists (aggregate if duplicates in invoice)
                      # Simplified: Just add line
                      PurchaseRequestLine.objects.create(
                          request=pr,
                          product=product,
                          quantity=qty,
                          uom=product.uom,
                          price_unit=product.standard_price, # Estimated cost
                          price_total=qty * product.standard_price
                      )
                 pr.save() # Recalculate total
                 created_count += 1
                 
        if created_count > 0:
            self.message_user(request, f"Created {created_count} Purchase Requests.")
        else:
             self.message_user(request, "No Purchase Requests created (Stock sufficient or no Vendor).", level='info')
    create_purchase_request.short_description = "Create Purchase Request (Shortage)"
    create_purchase_request.short_description = "Create Purchase Request (Shortage)"
    # autocomplete_fields = ['customer'] # Disabled to use raw_id_fields for Advanced Search UI
    autocomplete_fields = []
    raw_id_fields = ['customer']
    fieldsets = (
        (None, {
            'fields': (
                ('name', 'state'),
                ('customer', 'customer_name'),
                ('customer_phone', 'type'),
                ('date_invoice', 'date_due'),
                ('payment_method', 'payment_terms'),
                'amount_total'
            )
        }),
        ('Addresses (Snapshot)', {
            'fields': ('customer_address', 'billing_address'),
            'classes': ('collapse',),
        }),
    )
    change_form_template = 'admin/sales/invoice/invoice_change_form_v2.html'
    
    class Media:
        js = ('sales/js/sales_order_admin_v2.js', 'sales/js/invoice_updates.js')
        css = {'all': ('sales/css/sales_admin_v2.css',)}

    def display_amount_total(self, obj):
        return format_currency(obj.amount_total)
    display_amount_total.short_description = 'Total'

    def render_change_form(self, request, context, add=False, change=False, form_url='', obj=None):
        taxes = Tax.objects.filter(type_tax_use='sale').values('id', 'amount', 'amount_type', 'price_include')
        tax_dict = {str(t['id']): {'amount': float(t['amount']), 'type': t['amount_type'], 'price_include': t['price_include']} for t in taxes}
        config = CompanyConfiguration.get_solo()
        context['erp_default_tax_id'] = config.default_sale_tax_id
        context['erp_tax_data'] = json.dumps(tax_dict)
        return super().render_change_form(request, context, add, change, form_url, obj)

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.state != 'draft':
            return [f.name for f in self.model._meta.fields] + ['customer_name'] # Add extra fields not in model fields list if needed
        return self.readonly_fields

    def get_urls(self):
        urls = super().get_urls()
        from django.urls import path
        return [path('<int:object_id>/action/<str:action>/', self.admin_site.admin_view(self.process_action), name='invoice-action')] + urls

    def process_action(self, request, object_id, action):
        obj = get_object_or_404(Invoice, pk=object_id)
        try:
            if action == 'confirm':
                obj.action_invoice_post()
                messages.success(request, f"Invoice {obj.name} Posted.")
            elif action == 'pay':
                obj.register_payment()
                messages.success(request, f"Invoice {obj.name} Paid.")
            
            elif action == 'print':
                return render(request, 'sales/invoice_print.html', {'invoice': obj})
            
            elif action == 'create_pr':
                 # Reused logic from list action, but for single object
                 from purchase.models import PurchaseRequest, PurchaseRequestLine, Vendor
                 from inventory.models import StockQuant, ReorderingRule
                 from django.db.models import Sum
                 from decimal import Decimal
                 
                 needs_by_vendor = {}
                 products_processed = 0
                 
                 for line in obj.lines.all():
                    # if line.product.type != 'product': continue
                    products_processed += 1
                    
                    stock_qty = StockQuant.objects.filter(
                        product=line.product, 
                        location__usage='internal'
                    ).aggregate(Sum('quantity'))['quantity__sum'] or Decimal('0.0')
                    
                    qty_needed = line.quantity
                    qty_to_order = qty_needed - stock_qty
                    
                    if qty_to_order > 0:
                         rule = ReorderingRule.objects.filter(product=line.product, vendor__isnull=False).first()
                         vendor = rule.vendor if rule else Vendor.objects.first()
                         
                         if not vendor:
                             messages.warning(request, f"Skipping {line.product.name}: No Vendor found.")
                             continue
                             
                         if vendor not in needs_by_vendor:
                             needs_by_vendor[vendor] = []
                         needs_by_vendor[vendor].append( (line.product, qty_to_order) )
                 
                 created_count = 0
                 for vendor, items in needs_by_vendor.items():
                     pr = PurchaseRequest.objects.create(
                         vendor=vendor,
                         vendor_reference=f"From Invoice {obj.name}",
                         date_request=timezone.now(),
                         state='draft'
                     )
                     for product, qty in items:
                          PurchaseRequestLine.objects.create(
                              request=pr,
                              product=product,
                              quantity=qty,
                              uom=product.uom,
                              price_unit=product.standard_price,
                              price_total=qty * product.standard_price
                          )
                     pr.save()
                     created_count += 1
                 
                 if created_count > 0:
                     messages.success(request, f"Created {created_count} Purchase Request(s).")
                 elif products_processed > 0:
                     messages.info(request, "Stock sufficient. No Purchase Request needed.")
                 else:
                     messages.warning(request, "No storable products found.")

        except ValueError as e:
            messages.error(request, str(e))
        except Exception as e:
            messages.error(request, f"An unexpected error occurred: {str(e)}")
            
        return redirect('admin:sales_invoice_change', object_id)
