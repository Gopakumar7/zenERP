import os
from django.apps import AppConfig

class AIConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'ai'
    verbose_name = 'Artificial Intelligence'
    path = os.path.dirname(os.path.abspath(__file__))
