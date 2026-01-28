from django import template

register = template.Library()

@register.filter(name='sub')
def sub(value, arg):
    """Subtracts the arg from the value."""
    try:
        return float(value) - float(arg)
    except (ValueError, TypeError):
        return value

@register.filter(name='mul')
def mul(value, arg):
    """Multiplies the value by the arg."""
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return value

@register.filter(name='div')
def div(value, arg):
    """Divides the value by the arg."""
    try:
        return float(value) / float(arg)
    except (ValueError, TypeError):
        return value

@register.filter(name='add_float')
def add_float(value, arg):
    """Adds the arg to the value (float safe)."""
    try:
        return float(value) + float(arg)
    except (ValueError, TypeError):
        return value
