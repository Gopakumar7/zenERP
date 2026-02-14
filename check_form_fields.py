
import os
import django
from django.conf import settings

# Configure Django settings manually as we are in a script
if not settings.configured:
    settings.configure(
        INSTALLED_APPS=[
            'django.contrib.contenttypes',
            'django.contrib.auth',
            'src.access_control',
            'src.core', # dependency
        ],
        DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
    )
    django.setup()

from src.access_control.forms import UserFullCreationForm

form = UserFullCreationForm()
print("Fields in UserFullCreationForm:", list(form.fields.keys()))
