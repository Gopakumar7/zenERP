from django import template
from core.models import CompanyConfiguration

register = template.Library()

@register.filter
def currency(value):
    """
    Format a value with the configured currency symbol.
    Usage: {{ value|currency }}
    """
    try:
        config = CompanyConfiguration.get_solo()
        symbol = config.currency_symbol
        
        # Handle None or empty strings
        if value is None or value == '':
            return f"{symbol} 0.00"
            
        # Format as float with 2 decimal places
        formatted_value = "{:,.2f}".format(float(value))
        return f"{symbol} {formatted_value}"
    except (ValueError, TypeError):
        return value # Return original if not a number
