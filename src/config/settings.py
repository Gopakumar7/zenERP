"""
Django settings for MindZen ERP project.
"""
import os
import mimetypes
from pathlib import Path

# Fix for Windows: Explicitly register CSS MIME type
mimetypes.add_type("text/css", ".css", True)

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Quick-start development settings - unsuitable for production
SECRET_KEY = 'django-insecure-mindzen-erp-secret-key-change-in-production'
DEBUG = True
ALLOWED_HOSTS = ['*']

# Application definition
INSTALLED_APPS = [
    'core.apps_admin.MindZenAdminConfig', # Custom Admin Site
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    'rest_framework',
    # 'purchase', # Manual add since Engine missed it
    'core', # Core is required for Engine
    'accounts',
    'access_control',
    'finance',
    'inventory_fifo',
    'simple_history', # Audit Trails
]

# Dynamic Module Loading
from core.engine import Engine
try:
    engine = Engine(BASE_DIR) # Scan src directly
    discovered_apps = engine.get_django_apps()
    INSTALLED_APPS.extend(discovered_apps)
    ACTIVE_MODULES = discovered_apps  # Export for context processors
except ImportError:
    # Fallback if core not found yet (e.g. initial setup)
    pass
except Exception as e:
    print(f"Error loading modules: {e}")

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'simple_history.middleware.HistoryRequestMiddleware', # Audit User Tracking
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'core.middleware.TimezoneMiddleware', # Global Timezone Config
    'core.middleware.TenantMiddleware', # Multi-Tenancy
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.access_global_config',  # Global Config Access
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Database
import os
DATABASES = {
    'default': {
        'ENGINE': os.environ.get('DB_ENGINE', 'django.db.backends.postgresql'),
        'NAME': os.environ.get('DB_NAME', 'mindzenerp'),
        'USER': os.environ.get('DB_USER', 'postgres'),
        'PASSWORD': os.environ.get('DB_PASSWORD', 'postgres'),
        'HOST': os.environ.get('DB_HOST', 'localhost'),
        'PORT': os.environ.get('DB_PORT', '5432'),
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
]

AUTH_USER_MODEL = 'access_control.User'

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Date Format
# Date Format
DATE_INPUT_FORMATS = [
    '%d/%m/%Y',       # '06/02/2026'
    '%d-%m-%Y',       # '06-02-2026'
    '%Y-%m-%d',       # '2026-02-06'
    '%m/%d/%Y',       # '02/06/2026'
    '%m-%d-%Y',       # '02-06-2026'
]
DATETIME_INPUT_FORMATS = [
    '%d/%m/%Y %H:%M:%S',
    '%d/%m/%Y %H:%M',
    '%Y-%m-%d %H:%M:%S',
    '%Y-%m-%d %H:%M',
    '%Y-%m-%dT%H:%M:%S',
    '%Y-%m-%dT%H:%M',
]
USE_L10N = False # Disable Localization to ensure manual formats are strictly followed

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATICFILES_DIRS = [
    BASE_DIR / "static",
]

# Auth Redirect
LOGIN_URL = '/admin/login/'
LOGIN_REDIRECT_URL = '/'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
