from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Uom, UomCategory

@receiver(post_save, sender=Uom)
def create_category_from_uom(sender, instance, created, **kwargs):
    """
    When a new UoM is created, automatically create a corresponding Category
    with the same name, so it can be used as a parent for other units.
    """
    if created:
        UomCategory.objects.get_or_create(name=instance.name)
