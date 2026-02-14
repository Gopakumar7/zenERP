
import os
import sys
import django

# Add project root to path
sys.path.append(os.getcwd())

# Set settings module
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'src.config.settings') # Assuming standard structure

try:
    django.setup()
except Exception as e:
    # If setup fails, try to configure manually with correct paths
    from django.conf import settings
    if not settings.configured:
        settings.configure(
            INSTALLED_APPS=[
                'django.contrib.admin',
                'django.contrib.auth',
                'django.contrib.contenttypes',
                'django.contrib.sessions',
                'django.contrib.messages',
                'django.contrib.staticfiles',
                'src.access_control',
                'src.core',
                'src.accounts',
                'src.purchase',
                'src.sales',
                'src.inventory',
                 # Add other apps as needed or rely on discovery if possible
            ],
            DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': 'db.sqlite3'}},
            SECRET_KEY='secret',
        )
    django.setup()

from django.apps import apps

print("Available Models:")
for model in apps.get_models():
    print(f"- {model._meta.label} ({model._meta.verbose_name})")
