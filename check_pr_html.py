import os, sys, django
sys.path.append('src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()
from django.test import Client
from django.contrib.auth import get_user_model
import re

User = get_user_model()
c = Client()
u = User.objects.filter(is_superuser=True).first()
c.force_login(u)

# Get Purchase Request HTML
r_pr = c.get('/admin/purchase/purchaserequest/add/')
html = r_pr.content.decode('utf-8')

match = re.search(r'<input[^>]*name="([^"]*TOTAL_FORMS)"[^>]*>', html)
if match:
    match2 = re.search(r'value="([^"]*)"', match.group(0))
    val = match2.group(1) if match2 else 'NO VALUE'
    print('PR TOTAL_FORMS:', match.group(0), 'VALUE:', val)
else:
    print('PR TOTAL_FORMS NOT FOUND')
