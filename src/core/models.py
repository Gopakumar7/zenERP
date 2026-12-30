from django.db import models
from .tenant_context import get_current_tenant
import pytz

def _get_default_company_income_account():
    from django.db import connection
    from accounts.models import Account
    if 'accounts_account' not in connection.introspection.table_names():
        return None
    try: return Account.objects.get(code='400000').id
    except Exception: return None

def _get_default_company_expense_account():
    from django.db import connection
    from accounts.models import Account
    if 'accounts_account' not in connection.introspection.table_names():
        return None
    try: return Account.objects.get(code='600000').id
    except Exception: return None

def _get_default_company_stock_account():
    from django.db import connection
    from accounts.models import Account
    if 'accounts_account' not in connection.introspection.table_names():
        return None
    try: return Account.objects.get(code='100100').id
    except Exception: return None

def _get_default_company_stock_in_account():
    from django.db import connection
    from accounts.models import Account
    if 'accounts_account' not in connection.introspection.table_names():
        return None
    try: return Account.objects.get(code='200100').id
    except Exception: return None

def _get_default_company_stock_out_account():
    from django.db import connection
    from accounts.models import Account
    if 'accounts_account' not in connection.introspection.table_names():
        return None
    try: return Account.objects.get(code='100100').id
    except Exception: return None

class TenantManager(models.Manager):
    def get_queryset(self):
        tenant = get_current_tenant()
        if tenant:
            return super().get_queryset().filter(tenant=tenant)
        return super().get_queryset()

class TenantModel(models.Model):
    tenant = models.ForeignKey('tenant_management.Tenant', on_delete=models.CASCADE, null=True, blank=True)
    
    objects = TenantManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True

class CompanyConfiguration(TenantModel):
    """
    Singleton model to store global company settings.
    """
    company_name = models.CharField(max_length=255, default="My Company")
    
    # Currency Choices
    CURRENCIES = [
        ('USD', 'USD ($)'),
        ('EUR', 'EUR (€)'),
        ('INR', 'INR (₹)'),
        ('GBP', 'GBP (£)'),
        ('AED', 'AED (د.إ)'),
        ('CAD', 'CAD ($)'),
        ('AUD', 'AUD ($)'),
        ('JPY', 'JPY (¥)'),
        ('CNY', 'CNY (¥)'),
        ('SAR', 'SAR (﷼)'),
    ]
    
    CURRENCY_SYMBOLS = {
        'USD': '$',
        'EUR': '€',
        'INR': '₹',
        'GBP': '£',
        'AED': 'د.إ',
        'CAD': '$',
        'AUD': '$',
        'JPY': '¥',
        'CNY': '¥',
        'SAR': '﷼',
    }

    # Currency
    currency_code = models.CharField(max_length=3, choices=CURRENCIES, default="USD", verbose_name="Currency")
    currency_symbol = models.CharField(max_length=10, default="$", editable=False) # Auto-set
    
    # Tax Choices
    TAX_CHOICES = [
        ('VAT', 'VAT (Value Added Tax)'),
        ('GST', 'GST (Goods and Services Tax)'),
        ('Sales Tax', 'Sales Tax'),
        ('IVA', 'IVA (Impuesto al Valor Agregado)'),
        ('MwSt', 'MwSt (Mehrwertsteuer)'),
        ('HST', 'HST (Harmonized Sales Tax)'),
        ('PST', 'PST (Provincial Sales Tax)'),
        ('JCT', 'JCT (Japanese Consumption Tax)'),
        ('ZATKA', 'ZATKA (Saudi Arabia - E-Invoicing)'),
    ]
    
    # Tax
    tax_name = models.CharField(max_length=50, choices=TAX_CHOICES, default="VAT", verbose_name="Tax System")
    tax_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0.0, help_text="Default tax rate %")
    
    default_sale_tax = models.ForeignKey('accounts.Tax', on_delete=models.SET_NULL, null=True, blank=True, related_name='config_sale_tax', verbose_name="Default Sale Tax")
    default_purchase_tax = models.ForeignKey('accounts.Tax', on_delete=models.SET_NULL, null=True, blank=True, related_name='config_purchase_tax', verbose_name="Default Purchase Tax")
    
    # Timezone
    TIMEZONE_CHOICES = [(tz, tz) for tz in pytz.common_timezones]
    time_zone = models.CharField(max_length=50, choices=TIMEZONE_CHOICES, default='UTC')
    is_active = models.BooleanField(default=False, verbose_name="Active Configuration", help_text="Set this to True to make this the currently active configuration.")
    
    fiscal_lock_date = models.DateField(null=True, blank=True, help_text="Lock date for non-advisers")
    
    # ZATCA Localization Fields
    zatca_vat_number = models.CharField(max_length=50, default="310122345600003", verbose_name="ZATCA VAT Number")
    zatca_building_no = models.CharField(max_length=10, default="1234", verbose_name="ZATCA Building Number")
    zatca_street = models.CharField(max_length=150, default="Prince Sultan Rd", verbose_name="ZATCA Street Name")
    zatca_district = models.CharField(max_length=100, default="Al-Muruj", verbose_name="ZATCA District")
    zatca_city = models.CharField(max_length=100, default="Riyadh", verbose_name="ZATCA City")
    zatca_postal_code = models.CharField(max_length=10, default="12281", verbose_name="ZATCA Postal Code")
    zatca_private_key = models.TextField(blank=True, null=True, verbose_name="ZATCA ECDSA Private Key")
    zatca_public_key = models.TextField(blank=True, null=True, verbose_name="ZATCA ECDSA Public Key")
    zatca_compliance_csid = models.TextField(blank=True, null=True, verbose_name="ZATCA Compliance CSID Certificate")
    zatca_production_csid = models.TextField(blank=True, null=True, verbose_name="ZATCA Production CSID Certificate")
    
    # Default Product Accounts
    default_account_income = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='config_account_income', help_text="Default Income Account for new Products", default=_get_default_company_income_account)
    default_account_expense = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='config_account_expense', help_text="Default Expense Account for new Products", default=_get_default_company_expense_account)
    default_account_stock = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='config_account_stock', help_text="Default Stock Valuation Account for new Products", default=_get_default_company_stock_account)
    default_account_stock_in = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='config_account_stock_in', help_text="Default Stock Interim (Incoming) Account for new Products", default=_get_default_company_stock_in_account)
    default_account_stock_out = models.ForeignKey('accounts.Account', on_delete=models.SET_NULL, null=True, blank=True, related_name='config_account_stock_out', help_text="Default Stock Interim (Outgoing) Account for new Products", default=_get_default_company_stock_out_account)

    class Meta:
        verbose_name = "Company Configuration"
        verbose_name_plural = "Company Configurations"

    def save(self, *args, **kwargs):
        # Auto-set symbol
        if self.currency_code in self.CURRENCY_SYMBOLS:
            self.currency_symbol = self.CURRENCY_SYMBOLS[self.currency_code]
            
        # Auto-set Default Tax based on System if not set or if scope is invalid
        # This improves UX so user doesn't have to set it manually twice
        if self.tax_name:
            should_reset = False
            target_tax = None
            if not self.default_sale_tax:
                should_reset = True
            elif self.default_sale_tax.tax_scope and self.default_sale_tax.tax_scope != self.tax_name:
                 # Scope Mismatch (e.g. ZATKA tax selected while system changed to GST)
                 should_reset = True
            
            if should_reset:
                from accounts.models import Tax
                # Logic: Find a 'standard' tax for the scope
                target_tax = None
                if self.tax_name == 'ZATKA':
                    # Try to find 15%
                    target_tax = Tax.objects.filter(tax_scope='ZATKA', amount=15).first()
                    if not target_tax:
                         target_tax = Tax.objects.filter(tax_scope='ZATKA').first()
                elif self.tax_name == 'GST':
                    # Default to 18% as it's most common
                    target_tax = Tax.objects.filter(tax_scope='GST', amount=18).first()
                    if not target_tax:
                        target_tax = Tax.objects.filter(tax_scope='GST').first()
                elif self.tax_name == 'VAT':
                     target_tax = Tax.objects.filter(tax_scope='VAT').first()
                     
            if target_tax:
                self.default_sale_tax = target_tax
                # usually purchase tax is same rate input
                self.default_purchase_tax = target_tax

        from accounts.models import Account
        if not self.default_account_income:
            self.default_account_income = Account.objects.filter(code='400000').first()
        if not self.default_account_expense:
            self.default_account_expense = Account.objects.filter(code='600000').first()
        if not self.default_account_stock:
            self.default_account_stock = Account.objects.filter(code='100100').first()
        if not self.default_account_stock_in:
            self.default_account_stock_in = Account.objects.filter(code='200100').first()
        if not self.default_account_stock_out:
            self.default_account_stock_out = Account.objects.filter(code='100100').first()

        super(CompanyConfiguration, self).save(*args, **kwargs)
        
        # Ensure single active configuration (if this one is active, deactivate others)
        if self.is_active:
            CompanyConfiguration.objects.exclude(id=self.id).update(is_active=False)

    def __str__(self):
        return f"{self.company_name} ({'Active' if self.is_active else 'Inactive'})"

    @classmethod
    def get_solo(cls):
        # Return the active one
        active = cls.objects.filter(is_active=True).first()
        if active:
            return active
            
        # Fallback: if any exist, make the first one active
        first = cls.objects.first()
        if first:
            first.is_active = True
            first.save()
            return first
            
        # Create default
        return cls.objects.create(company_name="My Company", is_active=True)

class Sequence(TenantModel):
    code = models.CharField(max_length=50, unique=True, help_text="Sequence Code (e.g. sale.order)")
    name = models.CharField(max_length=100, help_text="Human readable name")
    prefix = models.CharField(max_length=50, default="DOC", help_text="Prefix (e.g. SO/%%(year)s/)")
    next_number = models.IntegerField(default=1)
    padding = models.IntegerField(default=3, help_text="Number of digits")
    active = models.BooleanField(default=True)
    
    def __str__(self):
        return f"{self.name} ({self.code})"

    @classmethod
    def next_code(cls, code, date_ref=None):
        """
        Get next number for a sequence code securely.
        Uses select_for_update to lock the row.
        """
        from django.db import transaction
        from django.utils import timezone
        
        if date_ref is None:
            date_ref = timezone.now()
            
        with transaction.atomic():
            # Lock the sequence row
            seq = cls.objects.select_for_update().filter(code=code).first()
            if not seq:
                # Auto-create if not exists (for ease of use)
                seq = cls.objects.create(code=code, name=code, prefix=f"{code.upper()}/%%(year)s/")
                # Re-select for lock
                seq = cls.objects.select_for_update().get(pk=seq.pk)

            # Format Prefix
            params = {
                'year': date_ref.strftime('%Y'),
                'month': date_ref.strftime('%m'),
                'day': date_ref.strftime('%d'),
                'y': date_ref.strftime('%y'),
            }
            try:
                formatted_prefix = seq.prefix % params
            except Exception:
                formatted_prefix = seq.prefix

            number = seq.next_number
            seq.next_number += 1
            seq.save()
            
            return f"{formatted_prefix}{str(number).zfill(seq.padding)}"
