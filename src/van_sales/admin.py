from django.contrib import admin
from django.urls import reverse
from django.shortcuts import redirect
from .models import VanSession, VanPayment, VanStockTemplate, VanStockTemplateLine, VanStockLoadUnload
from . import views

class PaymentInline(admin.TabularInline):
    model = VanPayment
    extra = 1

@admin.register(VanSession)
class VanSessionAdmin(admin.ModelAdmin):
    list_display = ('name', 'salesperson', 'van_location', 'start_date', 'state')
    list_filter = ('state', 'salesperson')
    inlines = [PaymentInline]

class TemplateLineInline(admin.TabularInline):
    model = VanStockTemplateLine
    extra = 1

@admin.register(VanStockTemplate)
class VanStockTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')
    inlines = [TemplateLineInline]
    verbose_name = "Van Template" # Explicit label if needed

@admin.register(VanStockLoadUnload)
class VanStockLoadUnloadAdmin(admin.ModelAdmin):
    """
    Acts as a launcher for the Van Loading Interface.
    Overrides changelist to show the custom view.
    """
    def changelist_view(self, request, extra_context=None):
        # Directly call the actual view function
        # This replaces the standard "List of VanStockLoadUnload objects"
        # with the functional Loading Interface.
        return views.van_loading(request)

    def has_add_permission(self, request):
        return False # No "Add" button

    def has_change_permission(self, request, obj=None):
        return True # Needed to access the view

    def has_delete_permission(self, request, obj=None):
        return False
