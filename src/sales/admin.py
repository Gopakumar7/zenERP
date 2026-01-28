from django.contrib import admin
from .models import SaleOrder, SaleOrderLine, Invoice, InvoiceLine, Customer
from core.models import CompanyConfiguration

def format_currency(value):
    config = CompanyConfiguration.get_solo()
    if value is None: return ""
    return f"{config.currency_symbol} {value:,.2f}"

class OrderLineInline(admin.TabularInline):
    model = SaleOrderLine
    extra = 1
    fields = ('product', 'quantity', 'uom', 'price_unit', 'display_subtotal')
    readonly_fields = ('display_subtotal',)

    def display_subtotal(self, obj):
        return format_currency(obj.subtotal)
    display_subtotal.short_description = 'Subtotal'

    def display_price_unit(self, obj):
        return format_currency(obj.price_unit)
    display_price_unit.short_description = 'Price Unit (Ref)'

    def has_delete_permission(self, request, obj=None):
        return True

@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('name', 'customer_code', 'phone', 'email', 'customer_type', 'credit_limit')
    search_fields = ('name', 'customer_code', 'phone', 'email')
    list_filter = ('customer_type',)

    def get_fields(self, request, obj=None):
        fields = super().get_fields(request, obj)
        if not obj:  # Adding new object
            # Remove customer_code from fields list if present
            # Default fields might be calculated dynamically if not specified, 
            # so we explicitly list distinct fields or manipulate list
            # simpler: return list without customer_code
            return ['name', 'phone', 'email', 'address_line1', 'city', 'state', 'country', 'postal_code', 'tax_number', 'customer_type', 'credit_limit']
        return ['customer_code', 'name', 'phone', 'email', 'address_line1', 'city', 'state', 'country', 'postal_code', 'tax_number', 'customer_type', 'credit_limit', 'created_at', 'updated_at']

    def get_readonly_fields(self, request, obj=None):
        if obj: # Editing
            return ('customer_code', 'created_at', 'updated_at')
        return ()

@admin.register(SaleOrder)
class SaleOrderAdmin(admin.ModelAdmin):
    list_display = ('name', 'customer', 'date_order', 'display_amount_total', 'state') 
    
    def display_amount_total(self, obj):
        return format_currency(obj.amount_total)
    display_amount_total.short_description = 'Total'
    display_amount_total.admin_order_field = 'amount_total' 
    inlines = [OrderLineInline]
    
    # Organize Fields
    fieldsets = (
        ('Order Details', {
            'fields': ('name', 'state', 'customer', 'validity_date')
        }),
        ('Customer Snapshot', {
            'fields': ('customer_phone', 'customer_address'),
            'description': "These fields are auto-filled from the Customer master but stored permanently with this order."
        }),
        ('Workflow', {
            'fields': ('display_amount_total',),
        }),
    )

    readonly_fields = ('name', 'display_amount_total', 'state') # State is now readonly
    change_form_template = 'admin/sales/saleorder/change_form.html'

    class Media:
        js = ('sales/js/sales_order_admin_v2.js',)
        css = {
            'all': ('sales/css/sales_admin_v2.css',)
        }

    def has_delete_permission(self, request, obj=None):
        if obj and obj.state not in ['draft', 'cancel']:
            return False
        return super().has_delete_permission(request, obj)

    def get_readonly_fields(self, request, obj=None):
        if obj: # Editing existing object
             return self.readonly_fields + ('customer', 'customer_phone', 'customer_address')
        return self.readonly_fields

    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('<int:object_id>/action/<str:action>/', self.admin_site.admin_view(self.process_action), name='saleorder-action'),
        ]
        return custom_urls + urls

    def process_action(self, request, object_id, action):
        from django.shortcuts import redirect
        from django.contrib import messages
        from django.utils import timezone
        
        obj = self.get_object(request, object_id)
        if not obj:
            messages.error(request, "Order not found.")
            return redirect('admin:sales_saleorder_changelist')

        if action == 'send_email':
            obj.state = 'sent'
            obj.sent_date = timezone.now()
            obj.sent_by = request.user
            obj.save()
            self.message_user(request, f"Quotation {obj.name} marked as SENT.")
            
        elif action == 'confirm':
            if obj.state not in ['draft', 'sent']:
                self.message_user(request, "Cannot confirm this order (Invalid state).", level=messages.ERROR)
            else:
                obj.state = 'sale'
                obj.save()
                self.message_user(request, f"Order {obj.name} CONFIRMED.")

        elif action == 'pay':
            obj.state = 'paid'
            obj.save()
            self.message_user(request, f"Order {obj.name} marked as PAID.")

        elif action == 'print':
            from django.http import HttpResponse
            from django.utils.html import linebreaks
            
            # Simple styles for print
            styles = """
                <style>
                    body { font-family: sans-serif; padding: 40px; }
                    .header { margin-bottom: 30px; }
                    .header h1 { margin: 0; }
                    .details { margin-bottom: 20px; }
                    .details p { margin: 5px 0; }
                    table { width: 100%; border-collapse: collapse; margin-bottom: 20px; }
                    th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
                    th { background-color: #f2f2f2; }
                    .total { text-align: right; font-size: 1.2em; font-weight: bold; margin-top: 20px; }
                </style>
            """
            
            content = f"""
            <html>
                <head><title>Order {obj.name}</title>{styles}</head>
                <body>
                    <div class="header">
                        <h1>Order: {obj.name}</h1>
                        <p>Date: {obj.date_order.strftime('%Y-%m-%d')}</p>
                    </div>
                    
                    <div class="details">
                        <strong>Customer:</strong><br>
                        {obj.customer.name if obj.customer else obj.customer_name}<br>
                        {f"Phone: {obj.customer_phone}<br>" if obj.customer_phone else ""}
                        <br>
                        <strong>Address:</strong><br>
                        {linebreaks(obj.customer_address) if obj.customer_address else "N/A"}
                    </div>
                    
                    <table>
                        <tr>
                            <th>Product</th>
                            <th>Qty</th>
                            <th>Price</th>
                            <th>Subtotal</th>
                        </tr>
                        {''.join([f'<tr><td>{l.product}</td><td>{l.quantity}</td><td>{format_currency(l.price_unit)}</td><td>{format_currency(l.subtotal)}</td></tr>' for l in obj.lines.all()])}
                    </table>
                    
                    <div class="total">
                        Total: {format_currency(obj.amount_total)}
                    </div>
                    
                    <script>window.print();</script>
                </body>
            </html>
            """
            return HttpResponse(content)

        elif action == 'cancel':
            obj.state = 'cancel'
            obj.save()
            self.message_user(request, f"Order {obj.name} CANCELLED.", level=messages.WARNING)
        
        return redirect('admin:sales_saleorder_change', object_id)

class InvoiceLineInline(admin.TabularInline):
    model = InvoiceLine
    extra = 1
    fields = ('product', 'quantity', 'uom', 'price_unit', 'taxes', 'price_tax', 'price_total')
    readonly_fields = ('price_tax', 'price_total')
    autocomplete_fields = ['product'] # Useful to have, requires search_fields on ProductAdmin which might be missing but is safer API

    def get_formset(self, request, obj=None, **kwargs):
        # Optional: restrict taxes queryset
        return super().get_formset(request, obj, **kwargs)

@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'customer', 'customer_name', 'date_invoice', 'display_amount_total', 'type', 'state', 'payment_method')
    list_filter = ('type', 'state', 'payment_method', 'date_invoice')

    def display_amount_total(self, obj):
        return format_currency(obj.amount_total)
    display_amount_total.short_description = 'Total'
    display_amount_total.admin_order_field = 'amount_total'
    display_amount_total.admin_order_field = 'amount_total'
    inlines = [InvoiceLineInline]
    readonly_fields = ('name',)
    change_form_template = 'admin/sales/invoice/change_form.html'

    class Media:
        js = ('sales/js/sales_order_admin_v2.js',)
        css = {
            'all': ('sales/css/sales_admin_v2.css',)
        }

    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('<int:object_id>/action/<str:action>/', self.admin_site.admin_view(self.process_action), name='invoice-action'),
        ]
        return custom_urls + urls

    def process_action(self, request, object_id, action):
        from django.shortcuts import redirect, get_object_or_404
        from django.contrib import messages
        from django.http import HttpResponse

        obj = get_object_or_404(Invoice, pk=object_id)

        if action == 'confirm':
            try:
                obj.action_invoice_post()
                messages.success(request, f"Invoice {obj.name} CONFIRMED and Posted to Accounts.")
            except Exception as e:
                messages.error(request, f"Error posting invoice: {str(e)}")
            return redirect('admin:sales_invoice_change', object_id)

        elif action == 'pay':
            try:
                obj.register_payment()
                messages.success(request, f'Invoice {obj.name} Payment Registered & Posted.')
            except Exception as e:
                messages.error(request, f"Error registering payment: {str(e)}")
            return redirect('admin:sales_invoice_change', object_id)

        elif action == 'print':
            # Logic to print (e.g., generate PDF)
            # For now, return a simple printable page
            content = f"""
            <html>
                <head><title>Invoice {obj.name}</title></head>
                <body style="font-family: sans-serif; padding: 20px;">
                    <h1>Invoice: {obj.name}</h1>
                    <p><strong>Customer:</strong> {obj.customer_name}</p>
                    <p><strong>Date:</strong> {obj.date_invoice}</p>
                    <p><strong>Total:</strong> {format_currency(obj.amount_total)}</p>
                    <hr>
                    <table border="1" cellpadding="5" cellspacing="0" width="100%">
                        <tr><th>Product</th><th>Qty</th><th>Price</th><th>Subtotal</th></tr>
                        {''.join([f'<tr><td>{l.product}</td><td>{l.quantity}</td><td>{format_currency(l.price_unit)}</td><td>{format_currency(l.subtotal)}</td></tr>' for l in obj.lines.all()])}
                    </table>
                    <script>window.print();</script>
                </body>
            </html>
            """
            return HttpResponse(content)

        return redirect('admin:sales_invoice_change', object_id)

    class Media:
        js = ('sales/js/sales_order_admin_v2.js',)
        css = {
            'all': ('sales/css/sales_admin_v2.css',)
        }
