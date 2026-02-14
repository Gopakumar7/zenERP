from django.db import models

class TaskGuide(models.Model):
    title = models.CharField(max_length=200)
    keywords = models.TextField(help_text="Comma-separated keywords for search matching")
    content = models.TextField(help_text="The steps or guide content")
    permission_required = models.CharField(
        max_length=100, 
        blank=True, 
        null=True, 
        help_text="Permission required to view this guide (e.g. 'purchase.add_purchaseorder')"
    )

    def __str__(self):
        return self.title
