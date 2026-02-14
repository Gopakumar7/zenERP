
import os
import django
from django.conf import settings

if not settings.configured:
    settings.configure(
        INSTALLED_APPS=[
            'django.contrib.contenttypes',
            'django.contrib.auth',
            'django.contrib.admin',
        ],
        DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
    )
    django.setup()

from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserCreationForm

print("Default add_fieldsets:", UserAdmin.add_fieldsets)
print("UserCreationForm declared fields:", list(UserCreationForm.base_fields.keys()))
print("UserCreationForm Meta fields:", UserCreationForm.Meta.fields)
