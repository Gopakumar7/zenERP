from django.contrib import admin
from .models import PaymentMethod, Payment

@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'type', 'account')

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('name', 'date', 'partner', 'vendor', 'amount', 'payment_type', 'state')
    list_filter = ('state', 'payment_type', 'date')
    search_fields = ('name', 'partner__name', 'partner__customer_code', 'partner__phone', 'partner__email', 'partner__tax_number')
    raw_id_fields = ['partner', 'vendor']
    actions = ['action_post_payments']

    class Media:
        js = (
            'admin/js/vendor/select2/select2.full.js',
            'admin/js/jquery.init.js',
            'admin/js/autocomplete.js',
        )
        css = {
            'all': ('admin/css/autocomplete.css',)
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
                        Q(partner__name__icontains=term) | \
                        Q(partner__customer_code__icontains=term) | \
                        Q(partner__phone__icontains=term) | \
                        Q(partner__email__icontains=term) | \
                        Q(partner__tax_number__icontains=term)
                queryset = queryset.filter(query)
        return queryset, use_distinct

    def action_post_payments(self, request, queryset):
        for obj in queryset:
            try:
                obj.action_post()
                self.message_user(request, f"Payment {obj.name} Posted.")
            except Exception as e:
                self.message_user(request, f"Error posting {obj.name}: {str(e)}", level='error')
    action_post_payments.short_description = "Confirm & Post Payments"
