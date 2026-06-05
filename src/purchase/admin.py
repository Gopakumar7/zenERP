from django import forms
from django.contrib import admin
from django.db import models
from django.forms import DateTimeInput
from .models import Vendor, PurchaseOrder, PurchaseOrderLine, GoodsReceipt

@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ('name', 'vendor_code', 'phone', 'email', 'tax_number')
    search_fields = ('name', 'vendor_code')
    readonly_fields = ('vendor_code',)

class PurchaseOrderLineInline(admin.TabularInline):
    model = PurchaseOrderLine
    template = 'admin/edit_inline/erp_tabular.html'
    extra = 0
    min_num = 1
    fields = ('product', 'quantity', 'uom', 'price_unit', 'taxes', 'subtotal', 'price_tax', 'price_total')
    readonly_fields = ('subtotal', 'price_tax', 'price_total')
    autocomplete_fields = ('product', 'taxes')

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

def create_grn(modeladmin, request, queryset):
    for po in queryset:
        if po.state == 'draft':
            po.state = 'purchase'
            po.save()
        # Create GRN
        grn = GoodsReceipt.objects.create(purchase_order=po)
        # Auto-process for simplicity in this MVP? 
        # Or let user process GRN separate. 
        # Typically GRN is separate step.
create_grn.short_description = "Confirm Order & Create GRN"

@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = ('name', 'vendor', 'date_order', 'amount_total', 'state')
    inlines = [PurchaseOrderLineInline]
    actions = [create_grn, 'action_run_automation']
    readonly_fields = ('name', 'state', 'sent_date', 'sent_by')
    autocomplete_fields = ['vendor']
    
    class Media:
        css = {'all': ('purchase/css/purchase_admin_v2.css',)}
        js = ('purchase/js/purchase_order_admin_v2.js',)

    def action_run_automation(self, request, queryset):
        from .services import run_reordering_check
        try:
            orders = run_reordering_check()
            if orders:
                self.message_user(request, f"Generated {len(orders)} Draft POs: {', '.join(orders)}")
            else:
                 self.message_user(request, "No low stock items found.")
        except Exception as e:
            self.message_user(request, f"Error: {e}", level='error')
    action_run_automation.short_description = "Run Reordering Rules (Low Stock Check)"
    change_form_template = 'admin/purchase/purchaseorder/change_form.html'

    class Media:
        css = {'all': ('purchase/css/purchase_admin_v2.css',)}
        js = ('purchase/js/purchase_order_admin_v2.js',)

    def render_change_form(self, request, context, add=False, change=False, form_url='', obj=None):
        from accounts.models import Tax
        from core.models import CompanyConfiguration
        import json
        from django.db.models import Q
        config = CompanyConfiguration.get_solo()
        taxes_qs = Tax.objects.filter(Q(type_tax_use='purchase') | Q(type_tax_use='sale'))
        if config and config.tax_name:
            taxes_qs = taxes_qs.filter(Q(tax_scope=config.tax_name) | Q(tax_scope__isnull=True) | Q(tax_scope=''))
        taxes = taxes_qs.values('id', 'name', 'amount', 'amount_type', 'price_include')
        tax_dict = {str(t['id']): {'name': t['name'], 'amount': float(t['amount']), 'type': t['amount_type'], 'price_include': t['price_include']} for t in taxes}
        context['erp_default_tax_id'] = config.default_purchase_tax_id
        context['erp_tax_data'] = json.dumps(tax_dict)
        context['erp_currency_symbol'] = config.currency_symbol
        return super().render_change_form(request, context, add, change, form_url, obj)

    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('<int:object_id>/action/<str:action>/', self.admin_site.admin_view(self.process_action), name='purchaseorder-action'),
        ]
        return custom_urls + urls

    def process_action(self, request, object_id, action):
        from django.shortcuts import redirect
        from django.contrib import messages
        from django.utils import timezone
        
        obj = self.get_object(request, object_id)
        if not obj:
            messages.error(request, "Order not found.")
            return redirect('admin:purchase_purchaseorder_changelist')

        if action == 'send_email':
            obj.state = 'sent'
            obj.sent_date = timezone.now()
            obj.sent_by = request.user
            obj.save()
            self.message_user(request, f"RFP {obj.name} marked as SENT.")
            
        elif action == 'confirm':
            # Allow confirm from Draft or Sent
            if obj.state in ['draft', 'sent']:
                obj.state = 'purchase'
                obj.save()
                
                # Auto-create GRN in Draft state
                from .models import GoodsReceipt
                grn, created = GoodsReceipt.objects.get_or_create(purchase_order=obj)
                
                # TRIGGER: Generate Draft Moves (Incoming Stock Visibility)
                grn.generate_moves()
                
                msg = f"Order {obj.name} CONFIRMED."
                if created:
                     msg += f" GRN {grn.name} Created (Incoming Moves Generated)."
                self.message_user(request, msg)
            else:
                self.message_user(request, "Cannot confirm this order (Invalid state).", level=messages.ERROR)

        elif action == 'pay':
            # Lock the order
            obj.state = 'done'
            obj.save()
            self.message_user(request, f"Order {obj.name} marked as PAID/LOCKED.")

        elif action == 'print':
            from django.shortcuts import render
            return render(request, 'purchase/purchase_order_print.html', {'order': obj})
        
        return redirect('admin:purchase_purchaseorder_change', object_id)

    def get_readonly_fields(self, request, obj=None):
        base_readonly = super().get_readonly_fields(request, obj)
        if obj and obj.state != 'draft':
            # Lock everything if not Draft
            return [f.name for f in self.model._meta.fields]
        return base_readonly

def process_grn(modeladmin, request, queryset):
    for grn in queryset:
        grn.process_receipt()
process_grn.short_description = "Validate Receipt (Add to Stock)"

@admin.register(GoodsReceipt)
class GoodsReceiptAdmin(admin.ModelAdmin):
    list_display = ('name', 'purchase_order', 'date_done', 'state')
    # Base readonly: State (workflow), Date (auto) - Name removed as requested
    readonly_fields = ('state', 'date_done') 
    change_form_template = 'admin/purchase/goodsreceipt/change_form.html'
    actions = [process_grn]

    class Media:
        js = ('purchase/js/purchase_po_preview.js',)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "purchase_order":
            # Exclude POs that already have a GRN
            # But if we are editing an EXISTING GRN, we must include its current PO.
            # 'request.resolver_match' can help identify if 'add' or 'change' or retrieving object ID.
            # Simpler: Get list of used IDs.
            processed_ids = GoodsReceipt.objects.values_list('purchase_order_id', flat=True)
            
            # Check if we are currently editing an object
            object_id = None
            if request.resolver_match and request.resolver_match.kwargs.get('object_id'):
                object_id = request.resolver_match.kwargs.get('object_id')
                try:
                    obj = GoodsReceipt.objects.get(pk=object_id)
                    # If editing, allow the current PO (remove from excluded list if present)
                    # Actually, better logic:
                    # Query = All POs EXCLUDE (Processed - Current)
                    current_po_id = obj.purchase_order.id
                    processed_ids = [p for p in processed_ids if p != current_po_id]
                except:
                    pass

            # Allow Purchase and Done states (Confirmed/Locked) as per user request
            kwargs["queryset"] = PurchaseOrder.objects.filter(state__in=['purchase', 'done']).exclude(id__in=processed_ids)
            
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def get_readonly_fields(self, request, obj=None):
        ro = list(self.readonly_fields)
        if obj: 
            # Editing existing object: PO cannot be changed
            ro.append('purchase_order')
        return ro


    def get_urls(self):
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('<int:object_id>/action/<str:action>/', self.admin_site.admin_view(self.process_action), name='goodsreceipt-action'),
        ]
        return custom_urls + urls

    def process_action(self, request, object_id, action):
        from django.shortcuts import redirect
        from django.contrib import messages
        
        obj = self.get_object(request, object_id)
        if not obj:
            return redirect('admin:purchase_goodsreceipt_changelist')

        if action == 'validate':
            if obj.state == 'draft':
                obj.process_receipt()
                self.message_user(request, f"GRN {obj.name} Validated. Stock Updated.")
            else:
                self.message_user(request, "Already Validated.", level=messages.WARNING)

        elif action == 'print':
            from django.shortcuts import render
            return render(request, 'purchase/goods_receipt_print.html', {'receipt': obj})
        
        return redirect('admin:purchase_goodsreceipt_change', object_id)

    def response_add(self, request, obj, post_url_continue=None):
        """Handle 'Save & Validate' action after creation."""
        if '_validate' in request.POST:
            if obj.state == 'draft':
                obj.process_receipt()
                self.message_user(request, f"GRN {obj.name} Created and Validated successfully.")
            return self.response_post_save_change(request, obj)
        return super().response_add(request, obj, post_url_continue)


from .models import VendorBill, VendorBillLine

class VendorBillLineInline(admin.TabularInline):
    model = VendorBillLine
    extra = 1
    fields = ('product', 'quantity', 'uom', 'price_unit', 'taxes', 'price_total')
    readonly_fields = ('price_total',)

@admin.register(VendorBill)
class VendorBillAdmin(admin.ModelAdmin):
    # Reordered fields: Vendor first, removed state/amount as per user request
    fields = ('vendor', 'purchase_order', 'date_bill', 'vendor_reference')
    list_display = ('name', 'vendor', 'date_bill', 'amount_total', 'state')
    list_filter = ('state', 'date_bill')
    # inlines = [VendorBillLineInline] # User requested removal
    actions = ['action_post_bill', 'action_register_payment']
    raw_id_fields = ['vendor', 'purchase_order']
    
    class Media:
        js = (
            'purchase/js/purchase_po_preview.js', # Existing preview
            'purchase/js/purchase_bill.js',       # New dynamic filtering
        )
    
    def action_post_bill(self, modeladmin, request, queryset):
        for obj in queryset:
            try:
                obj.action_post()
                modeladmin.message_user(request, f"Bill {obj.name} Posted.")
            except Exception as e:
                modeladmin.message_user(request, f"Error on {obj.name}: {str(e)}", level='error')
    action_post_bill.short_description = "Post Selected Bills"

    def action_register_payment(self, modeladmin, request, queryset):
        for obj in queryset:
            try:
                obj.register_payment()
                modeladmin.message_user(request, f"Bill {obj.name} Paid.")
            except Exception as e:
                modeladmin.message_user(request, f"Error on {obj.name}: {str(e)}", level='error')
    action_register_payment.short_description = "Register Payment (Full Amount)"

# --- Purchase Request Admin (Quick Buy) ---
from .models import PurchaseRequest, PurchaseRequestLine

class PurchaseRequestLineInline(admin.TabularInline):
    model = PurchaseRequestLine
    template = 'admin/edit_inline/erp_tabular.html'
    extra = 0
    min_num = 1
    fields = ('product', 'quantity', 'uom', 'price_unit', 'taxes', 'price_subtotal', 'price_tax', 'price_total')
    readonly_fields = ('price_subtotal', 'price_tax', 'price_total')
    autocomplete_fields = ('product', 'taxes')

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

    def get_extra(self, request, obj=None, **kwargs):
        # Controlled by FormSet
        return 0

    def get_formset(self, request, obj=None, **kwargs):
        FormSet = super().get_formset(request, obj, **kwargs)
        
        if request.GET.get('source_invoice'):
            from sales.models import Invoice
            from inventory.models import StockQuant
            from django.db.models import Sum
            from decimal import Decimal
            
            invoice_id = request.GET.get('source_invoice')
            
            class PreFilledFormSet(FormSet):
                def __init__(self, *args, **kwargs):
                    # Only allow pre-filling if form is UNBOUND (GET request)
                    # If bound (POST), we want initial to be empty so has_changed() returns True.
                    if not kwargs.get('data') and (not kwargs.get('instance') or not kwargs['instance'].pk):
                        print(f"\n>>> LOGIC EXECUTED: PurchaseRequest Pre-filling Triggered (Source Invoice: {invoice_id})")
                        # Calculate Initial
                        try:
                            invoice = Invoice.objects.get(pk=invoice_id)
                            initial_list = []
                            for line in invoice.lines.all():
                                # if line.product.type != 'product': continue
                                stock_qty = StockQuant.objects.filter(product=line.product, location__usage='internal').aggregate(Sum('quantity'))['quantity__sum'] or Decimal('0.0')
                                needed = line.quantity - stock_qty
                                if needed > 0:
                                    # Prioritize Price & Tax Fetching
                                    price = line.product.standard_price
                                    from .models import get_default_purchase_tax
                                    tax = get_default_purchase_tax()
                                    
                                    from .models import PurchaseOrderLine
                                    last_line = PurchaseOrderLine.objects.filter(product=line.product).order_by('-id').first()
                                    if last_line:
                                        price = last_line.price_unit
                                        tax = last_line.taxes_id
                                        print(f"DEBUG ADMIN: Found Latest Purchase Price for {line.product.name}: {price}, Tax: {tax}")
                                    else:
                                        print(f"DEBUG ADMIN: No Previous Purchase for {line.product.name}, using Standard Price: {price}, Default Tax: {tax}")

                                    initial_list.append({
                                        'product': line.product,
                                        'quantity': needed,
                                        'uom': line.product.uom,
                                        'price_unit': price,
                                        'taxes': tax,
                                        'price_total': needed * price # Simplified, save() will recalculate
                                    })
                            kwargs['initial'] = initial_list
                            # CRITICAL: Set extra to 1
                            # One extra form is needed for the 'template' row in erp_tabular.html
                            self.extra = 1
                        except Exception as e:
                            print(f"Error pre-filling: {e}")
                    super().__init__(*args, **kwargs)

            return PreFilledFormSet
        
        return FormSet

class PurchaseRequestForm(forms.ModelForm):
    date_request = forms.DateTimeField(
        widget=forms.DateTimeInput(
            attrs={'type': 'datetime-local'},
            format='%Y-%m-%dT%H:%M'
        ),
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S']
    )

    class Meta:
        model = PurchaseRequest
        fields = '__all__'


@admin.register(PurchaseRequest)
class PurchaseRequestAdmin(admin.ModelAdmin):
    form = PurchaseRequestForm
    list_display = ('name_display', 'vendor', 'date_request', 'amount_total', 'state')
    fields = ('name_display', 'vendor', 'vendor_reference', 'date_request', 'state', 'amount_total')
    inlines = [PurchaseRequestLineInline]
    readonly_fields = ('name_display', 'state', 'amount_total')
    autocomplete_fields = ['vendor']
    actions = ['action_post_request', 'action_pay_request']

    class Media:
        css = {'all': ('admin/css/autocomplete.css', 'purchase/css/purchase_admin_v2.css')}
        js = (
            'admin/js/vendor/select2/select2.full.js',
            'admin/js/jquery.init.js',
            'admin/js/autocomplete.js',
            'purchase/js/purchase_order_admin_v2.js'
        )

    def render_change_form(self, request, context, add=False, change=False, form_url='', obj=None):
        from accounts.models import Tax
        from core.models import CompanyConfiguration
        import json
        from django.db.models import Q
        config = CompanyConfiguration.get_solo()
        taxes_qs = Tax.objects.filter(Q(type_tax_use='purchase') | Q(type_tax_use='sale'))
        if config and config.tax_name:
            taxes_qs = taxes_qs.filter(Q(tax_scope=config.tax_name) | Q(tax_scope__isnull=True) | Q(tax_scope=''))
        taxes = taxes_qs.values('id', 'name', 'amount', 'amount_type', 'price_include')
        tax_dict = {str(t['id']): {'name': t['name'], 'amount': float(t['amount']), 'type': t['amount_type'], 'price_include': t['price_include']} for t in taxes}
        context['erp_default_tax_id'] = config.default_purchase_tax_id
        context['erp_tax_data'] = json.dumps(tax_dict)
        context['erp_currency_symbol'] = config.currency_symbol
        return super().render_change_form(request, context, add, change, form_url, obj)

    def name_display(self, obj):
        if obj and obj.pk:
            return obj.name
            
        # If we are creating a new object, preview the sequence
        from .models import PurchaseRequest
        from django.utils import timezone
        year = timezone.now().year
        count = PurchaseRequest.objects.count() + 1
        return f"PREQ/{year}/{str(count).zfill(4)}"
    name_display.short_description = "PR Number"

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        if request.GET.get('source_invoice'):
             from sales.models import Invoice
             try:
                 invoice = Invoice.objects.get(pk=request.GET.get('source_invoice'))
                 initial['vendor_reference'] = f"From Invoice {invoice.name}"
             except: pass
        return initial

    def action_post_request(self, modeladmin, request, queryset):
        for obj in queryset:
            try:
                obj.action_post()
                modeladmin.message_user(request, f"Request {obj.name} Posted (Stock + Debt Created).")
            except Exception as e:
                modeladmin.message_user(request, f"Error on {obj.name}: {e}", level='error')
    action_post_request.short_description = "Post Request (Confirm & Receive)"

    def action_pay_request(self, modeladmin, request, queryset):
        for obj in queryset:
            try:
                obj.register_payment()
                modeladmin.message_user(request, f"Request {obj.name} Paid.")
            except Exception as e:
                modeladmin.message_user(request, f"Error on {obj.name}: {e}", level='error')
    action_pay_request.short_description = "Register Payment"

    change_form_template = 'admin/purchase/purchaserequest/change_form.html'

    def get_urls(self):
        urls = super().get_urls()
        from django.urls import path
        return [path('<int:object_id>/action/<str:action>/', self.admin_site.admin_view(self.process_action), name='purchaserequest-action')] + urls

    def process_action(self, request, object_id, action):
        from django.shortcuts import redirect, get_object_or_404
        from django.contrib import messages
        
        obj = get_object_or_404(PurchaseRequest, pk=object_id)
        try:
            if action == 'confirm':
                obj.action_post()
                messages.success(request, f"Request {obj.name} Posted (Stock Received).")
            elif action == 'pay':
                obj.register_payment()
                messages.success(request, f"Request {obj.name} Paid.")
            
            elif action == 'print':
                from django.shortcuts import render
                return render(request, 'purchase/purchase_request_print.html', {'request': obj})

        except Exception as e:
            messages.error(request, f"Error: {str(e)}")
            
        return redirect('admin:purchase_purchaserequest_change', object_id)
