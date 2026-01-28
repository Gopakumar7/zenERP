from django.db import models
import pytz

class CompanyConfiguration(models.Model):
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
    
    # Timezone
    TIMEZONE_CHOICES = [(tz, tz) for tz in pytz.common_timezones]
    time_zone = models.CharField(max_length=50, choices=TIMEZONE_CHOICES, default='UTC')
    
    class Meta:
        verbose_name = "Company Configuration"
        verbose_name_plural = "Company Configuration"

    def save(self, *args, **kwargs):
        # Ensure only one instance exists
        self.pk = 1
        
        # Auto-set symbol
        if self.currency_code in self.CURRENCY_SYMBOLS:
            self.currency_symbol = self.CURRENCY_SYMBOLS[self.currency_code]
            
        super(CompanyConfiguration, self).save(*args, **kwargs)

    def __str__(self):
        return self.company_name

    @classmethod
    def get_solo(cls):
        obj, created = cls.objects.get_or_create(pk=1)
        return obj
