
import os
import sys
import django
import json
from django.test import RequestFactory
from django.contrib.auth import get_user_model

sys.path.append(os.path.join(os.getcwd(), 'src'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

User = get_user_model()
from chatbot.views import chat_api
from django.contrib.auth.models import Permission

# Create a test user with purchase permissions
user_purchase, _ = User.objects.get_or_create(username='user_purchase')
if not user_purchase.check_password('testpass'):
    user_purchase.set_password('testpass')
    user_purchase.save()

# Assign permissions
try:
    perms = Permission.objects.filter(codename__in=['add_purchaseorder', 'add_purchaserequest', 'view_saleorder'], content_type__app_label__in=['purchase', 'sales'])
    user_purchase.user_permissions.add(*perms)
except Exception as e:
    print(f"Error assigning perms: {e}")

# Create a test user with NO permissions
user_basic, _ = User.objects.get_or_create(username='user_basic')
user_basic.user_permissions.clear()

factory = RequestFactory()

def test_query(user, query):
    print(f"\nUser: {user.username}, Query: '{query}'")
    request = factory.post(
        '/chatbot/api/',
        data=json.dumps({'query': query}),
        content_type='application/json'
    )
    request.user = user
    response = chat_api(request)
    if response.status_code == 200:
        data = json.loads(response.content)
        print("Response:", data.get('content') or data.get('error'))
    else:
        print("Error:", response.status_code, response.content)

# Test 1: User with permission asking about Purchase Order
test_query(user_purchase, "How to create a Purchase Order")

# Test 2: User WITHOUT permission asking about Purchase Order
test_query(user_basic, "How to create a Purchase Order")

# Test 3: General help (no permission required)
test_query(user_basic, "help")

# Test 4: Unknown query
test_query(user_purchase, "How to fly to the moon")

# Test 5: Invoice Print (Partial / Natural language match)
test_query(user_purchase, "how can i print invoice") # Should match "How to print an Invoice"

# Test 6: Purchase Request
test_query(user_purchase, "create purchase request") 
