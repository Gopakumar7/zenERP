from django.contrib import admin
from .models import PaymentMethod, Payment

@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'type', 'account')

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('name', 'date', 'partner', 'vendor', 'amount', 'payment_type', 'state')
    list_filter = ('state', 'payment_type', 'date')
    actions = ['action_post_payments']

    def action_post_payments(self, request, queryset):
        for obj in queryset:
            try:
                obj.action_post()
                self.message_user(request, f"Payment {obj.name} Posted.")
            except Exception as e:
                self.message_user(request, f"Error posting {obj.name}: {str(e)}", level='error')
    action_post_payments.short_description = "Confirm & Post Payments"
