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
    template = 'admin/edit_inline/erp_tabular_v11.html'
    extra = 0
    min_num = 1
    fields = ('product', 'quantity', 'uom', 'price_unit', 'discount', 'batch', 'batch_purchase_cost', 'latest_purchase_cost', 'taxes', 'price_total')
    readonly_fields = ('batch_purchase_cost', 'latest_purchase_cost')
    autocomplete_fields = ['product', 'taxes']

    def formfield_for_dbfield(self, db_field, **kwargs):
        if db_field.name == 'quantity':
            kwargs['widget'] = NumberInput(attrs={'step': '1', 'style': 'width: 80px;'})
        return super().formfield_for_dbfield(db_field, **kwargs)

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "taxes":
            from core.models import CompanyConfiguration
            from django.db.models import Q
            config = CompanyConfiguration.get_solo()
            if config and config.tax_name:
                kwargs["queryset"] = db_field.related_model.objects.filter(
                    Q(tax_scope=config.tax_name) | Q(tax_scope__isnull=True) | Q(tax_scope='')
                )
        return super().formfield_for_manytomany(db_field, request, **kwargs)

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
    template = 'admin/edit_inline/erp_tabular_v11.html'
    extra = 0
    min_num = 1
    fields = ('product', 'quantity', 'uom', 'price_unit', 'discount', 'batch', 'batch_purchase_cost', 'latest_purchase_cost', 'taxes', 'price_tax', 'price_total')
    readonly_fields = ('price_tax', 'batch_purchase_cost', 'latest_purchase_cost')
    autocomplete_fields = ['product', 'taxes']

    def formfield_for_dbfield(self, db_field, **kwargs):
        if db_field.name == 'quantity':
            kwargs['widget'] = NumberInput(attrs={'step': '1', 'style': 'width: 80px;'})
        return super().formfield_for_dbfield(db_field, **kwargs)

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "taxes":
            from core.models import CompanyConfiguration
            from django.db.models import Q
            config = CompanyConfiguration.get_solo()
            if config and config.tax_name:
                kwargs["queryset"] = db_field.related_model.objects.filter(
                    Q(tax_scope=config.tax_name) | Q(tax_scope__isnull=True) | Q(tax_scope='')
                )
        return super().formfield_for_manytomany(db_field, request, **kwargs)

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
    
    def get_search_results(self, request, queryset, search_term):
        from django.db.models import Q
        use_distinct = False
        if search_term:
            import re
            terms = re.split(r'[\s,]+', search_term)
            for term in terms:
                if not term: continue
                query = Q(name__icontains=term) | \
                        Q(customer_code__icontains=term) | \
                        Q(phone__icontains=term) | \
                        Q(email__icontains=term) | \
                        Q(tax_number__icontains=term)
                queryset = queryset.filter(query)
        return queryset, use_distinct
        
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

from django import forms

class SaleOrderForm(forms.ModelForm):
    date_order = forms.DateTimeField(
        widget=forms.DateTimeInput(
            attrs={'type': 'datetime-local'},
            format='%Y-%m-%dT%H:%M'
        ),
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d'],
        required=True,
    )
    validity_date = forms.DateField(
        widget=forms.DateInput(
            attrs={'type': 'date'},
            format='%Y-%m-%d'
        ),
        input_formats=['%Y-%m-%d', '%m/%d/%Y'],
        required=False,
    )
    class Meta:
        model = SaleOrder
        fields = '__all__'

@admin.register(SaleOrder)
class SaleOrderAdmin(admin.ModelAdmin):
    form = SaleOrderForm
    list_display = ('name', 'customer', 'date_order', 'display_amount_total', 'state')
    inlines = [OrderLineInline]
    readonly_fields = ('name', 'display_amount_total', 'state', 'date_order')
    search_fields = ('name', 'customer__name', 'customer__customer_code', 'customer__phone', 'customer__email', 'customer__tax_number')
    
    def get_search_results(self, request, queryset, search_term):
        from django.db.models import Q
        use_distinct = False
        if search_term:
            import re
            terms = re.split(r'[\s,]+', search_term)
            for term in terms:
                if not term: continue
                query = Q(name__icontains=term) | \
                        Q(customer__name__icontains=term) | \
                        Q(customer__customer_code__icontains=term) | \
                        Q(customer__phone__icontains=term) | \
                        Q(customer__email__icontains=term) | \
                        Q(customer__tax_number__icontains=term)
                queryset = queryset.filter(query)
        return queryset, use_distinct

    change_form_template = 'admin/sales/invoice/change_form.html'
    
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
        js = (
            'admin/js/vendor/select2/select2.full.js',
            'admin/js/jquery.init.js',
            'admin/js/autocomplete.js',
            'sales/js/sales_order_admin_v10.js'
        )
        css = {
            'all': ('admin/css/autocomplete.css', 'sales/css/sales_admin_v2.css')
        }

    raw_id_fields = ['customer']

    def display_amount_total(self, obj):
        return format_currency(obj.amount_total)
    display_amount_total.short_description = 'Total'

    def render_change_form(self, request, context, add=False, change=False, form_url='', obj=None):
        print("\n[MindZen] RENDERING SALE ORDER ADMIN - TEMPLATE: admin/sales/saleorder/change_form.html")
        config = CompanyConfiguration.get_solo()
        from django.db.models import Q
        taxes_qs = Tax.objects.filter(Q(type_tax_use='purchase') | Q(type_tax_use='sale'))
        if config and config.tax_name:
            taxes_qs = taxes_qs.filter(Q(tax_scope=config.tax_name) | Q(tax_scope__isnull=True) | Q(tax_scope=''))
        taxes = taxes_qs.values('id', 'name', 'amount', 'amount_type', 'price_include')
        tax_dict = {str(t['id']): {'name': t['name'], 'amount': float(t['amount']), 'type': t['amount_type'], 'price_include': t['price_include']} for t in taxes}
        
        default_tax_id = config.default_sale_tax_id
        if not default_tax_id and config.tax_name:
            first_tax = taxes_qs.filter(tax_scope=config.tax_name).order_by('id').first()
            if first_tax:
                default_tax_id = first_tax['id'] if isinstance(first_tax, dict) else first_tax.id

        context['erp_default_tax_id'] = default_tax_id
        context['erp_tax_data'] = json.dumps(tax_dict)
        context['erp_currency_symbol'] = config.currency_symbol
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
    search_fields = ('name', 'customer__name', 'customer__customer_code', 'customer__phone', 'customer__email', 'customer__tax_number')
    actions = ['create_purchase_request_list']
    raw_id_fields = ['customer']
    change_form_template = 'admin/sales/invoice/change_form.html'
    change_list_template = 'admin/sales/invoice/change_list.html'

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

    class Media:
        js = (
            'admin/js/vendor/select2/select2.full.js',
            'admin/js/jquery.init.js',
            'admin/js/autocomplete.js',
            'sales/js/sales_order_admin_v10.js',
        )
        css = {
            'all': ('admin/css/autocomplete.css', 'sales/css/sales_admin_v2.css')
        }

    def get_search_results(self, request, queryset, search_term):
        from django.db.models import Q
        use_distinct = False
        if search_term:
            import re
            terms = re.split(r'[\s,]+', search_term)
            for term in terms:
                if not term: continue
                query = Q(name__icontains=term) | \
                        Q(customer__name__icontains=term) | \
                        Q(customer__customer_code__icontains=term) | \
                        Q(customer__phone__icontains=term) | \
                        Q(customer__email__icontains=term) | \
                        Q(customer__tax_number__icontains=term)
                queryset = queryset.filter(query)
        return queryset, use_distinct

    def display_amount_total(self, obj):
        return format_currency(obj.amount_total)
    display_amount_total.short_description = 'Total'

    def render_change_form(self, request, context, add=False, change=False, form_url='', obj=None):
        print("\n[MindZen] RENDERING INVOICE ADMIN - TEMPLATE: admin/sales/invoice/change_form.html")
        config = CompanyConfiguration.get_solo()
        from django.db.models import Q
        taxes_qs = Tax.objects.filter(Q(type_tax_use='purchase') | Q(type_tax_use='sale'))
        if config and config.tax_name:
            taxes_qs = taxes_qs.filter(Q(tax_scope=config.tax_name) | Q(tax_scope__isnull=True) | Q(tax_scope=''))
        taxes = taxes_qs.values('id', 'name', 'amount', 'amount_type', 'price_include')
        tax_dict = {str(t['id']): {'name': t['name'], 'amount': float(t['amount']), 'type': t['amount_type'], 'price_include': t['price_include']} for t in taxes}
        context['erp_default_tax_id'] = config.default_sale_tax_id
        context['erp_tax_data'] = json.dumps(tax_dict)
        context['erp_currency_symbol'] = config.currency_symbol
        return super().render_change_form(request, context, add=add, change=change, form_url=form_url, obj=obj)

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.state != 'draft':
            return [f.name for f in self.model._meta.fields] + ['customer_name']
        return self.readonly_fields

    def get_urls(self):
        urls = super().get_urls()
        from django.urls import path
        return [
            path('<int:object_id>/action/<str:action>/', self.admin_site.admin_view(self.process_action), name='invoice-action'),
            path('react-add/', self.admin_site.admin_view(self.react_view), name='invoice-react-add'),
            path('<int:object_id>/react-change/', self.admin_site.admin_view(self.react_view), name='invoice-react-change'),
        ] + urls

    def react_view(self, request, object_id=None):
        context = dict(
            self.admin_site.each_context(request),
            title="React Invoice",
            object_id=object_id,
            is_popup=False,
            to_field="",
            cl=None,
            has_add_permission=self.has_add_permission(request),
            has_view_permission=self.has_view_permission(request),
            has_change_permission=self.has_change_permission(request),
            has_delete_permission=self.has_delete_permission(request),
            has_absolute_url=False,
            opts=self.opts,
            save_as=False,
            show_save=False,
            show_save_and_continue=False,
        )
        return render(request, 'admin/sales/invoice/react_change_form.html', context)

    def process_action(self, request, object_id, action):
        obj = get_object_or_404(Invoice.all_objects, pk=object_id)
        is_react = request.GET.get('react') == 'true'
        try:
            if action == 'confirm':
                obj.action_invoice_post()
                messages.success(request, f"Invoice {obj.name} confirmed and posted.")
            elif action == 'pay':
                obj.register_payment()
                messages.success(request, f"Invoice {obj.name} marked as paid.")
            elif action == 'print':
                return render(request, 'sales/invoice_print.html', {'invoice': obj})
            elif action == 'create_pr':
                self.create_pr_internal(request, obj)
            elif action == 'cancel':
                if obj.state in ['draft', 'posted']:
                    obj.state = 'cancel'
                    obj.save()
                    messages.warning(request, f"Invoice {obj.name} has been cancelled.")
                else:
                    messages.error(request, f"Invoice {obj.name} cannot be cancelled in its current state ({obj.state}).")
            elif action == 'delete':
                if obj.state == 'draft':
                    name = obj.name
                    obj.delete()
                    messages.success(request, f"Invoice {name} has been deleted.")
                    if is_react:
                        return redirect('/admin/sales/invoice/')
                    return redirect('admin:sales_invoice_changelist')
                else:
                    messages.error(request, f"Only draft invoices can be deleted.")
        except ValueError as e:
            messages.error(request, str(e))
        except Exception as e:
            messages.error(request, f"An unexpected error occurred: {str(e)}")

        if is_react:
            if action in ['cancel', 'delete']:
                return redirect('/admin/sales/invoice/')
            return redirect('admin:invoice-react-change', object_id)
        return redirect('admin:sales_invoice_change', object_id)

    def create_purchase_request_list(self, request, queryset):
        created_count = 0
        for invoice in queryset:
            self.create_pr_internal(request, invoice)
            created_count += 1
        if created_count > 0:
            self.message_user(request, f"Processed {created_count} Invoices for Purchase Requests.")
    create_purchase_request_list.short_description = "Create Purchase Request (Shortage)"

    def create_pr_internal(self, request, invoice):
        from purchase.models import PurchaseRequest, PurchaseRequestLine, Vendor
        from inventory.models import StockQuant, ReorderingRule
        from django.db.models import Sum
        from decimal import Decimal
        
        needs_by_vendor = {}
        for line in invoice.lines.all():
            stock_qty = StockQuant.objects.filter(product=line.product, location__usage='internal').aggregate(Sum('quantity'))['quantity__sum'] or Decimal('0.0')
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
        
        for vendor, items in needs_by_vendor.items():
            pr = PurchaseRequest.objects.create(
                vendor=vendor,
                vendor_reference=f"From Invoice {invoice.name}",
                date_request=timezone.now(),
                state='draft'
            )
            for product, qty in items:
                PurchaseRequestLine.objects.create(
                    request=pr, product=product, quantity=qty, uom=product.uom,
                    price_unit=product.standard_price, price_total=qty * product.standard_price
                )
            pr.save()
            messages.success(request, f"Created Purchase Request for {vendor.name}")
