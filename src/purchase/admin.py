from django.contrib import admin
from .models import Vendor, PurchaseOrder, PurchaseOrderLine, GoodsReceipt

@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ('name', 'vendor_code', 'phone', 'email', 'tax_number')
    search_fields = ('name', 'vendor_code')

class PurchaseOrderLineInline(admin.TabularInline):
    model = PurchaseOrderLine
    extra = 1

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
    actions = [create_grn]
    readonly_fields = ('name', 'state', 'sent_date', 'sent_by')
    change_form_template = 'admin/purchase/purchaseorder/change_form.html'

    class Media:
        js = ('purchase/js/purchase_order_admin.js',)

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
                
                msg = f"Order {obj.name} CONFIRMED."
                if created:
                     msg += f" GRN {grn.name} Created."
                self.message_user(request, msg)
            else:
                self.message_user(request, "Cannot confirm this order (Invalid state).", level=messages.ERROR)

        elif action == 'pay':
            # Lock the order
            obj.state = 'done'
            obj.save()
            self.message_user(request, f"Order {obj.name} marked as PAID/LOCKED.")
        
        return redirect('admin:purchase_purchaseorder_change', object_id)

    def get_readonly_fields(self, request, obj=None):
        base_readonly = super().get_readonly_fields(request, obj)
        if obj and obj.state == 'done':
            # Lock everything if Done
            return [f.name for f in self.model._meta.fields]
        return base_readonly

def process_grn(modeladmin, request, queryset):
    for grn in queryset:
        grn.process_receipt()
process_grn.short_description = "Validate Receipt (Add to Stock)"

@admin.register(GoodsReceipt)
class GoodsReceiptAdmin(admin.ModelAdmin):
    list_display = ('name', 'purchase_order', 'date_done', 'state')
    # Base readonly: Name (auto), State (workflow), Date (auto)
    readonly_fields = ('name', 'state', 'date_done') 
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

            kwargs["queryset"] = PurchaseOrder.objects.filter(state='purchase').exclude(id__in=processed_ids)
            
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
    list_display = ('name', 'vendor', 'date_bill', 'amount_total', 'state')
    list_filter = ('state', 'date_bill')
    inlines = [VendorBillLineInline]
    actions = ['action_post_bill', 'action_register_payment']
    
    class Media:
        js = ('purchase/js/purchase_po_preview.js',)
    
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
