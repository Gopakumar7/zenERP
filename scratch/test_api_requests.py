import os
import sys
import django

sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.test import Client
from access_control.models import User

client = Client()
user = User.objects.get(username='admin')
client.force_login(user)

print("--- Calling /sales/api/v1/customers/ ---")
res = client.get('/sales/api/v1/customers/')
print(f"Status Code: {res.status_code}")
print(f"Response data: {res.json()}")

print("\n--- Calling /sales/api/v1/products/ ---")
res = client.get('/sales/api/v1/products/')
print(f"Status Code: {res.status_code}")
print(f"Response data: {res.json()}")
