
import os
import sys
import django

sys.path.append(os.path.join(os.getcwd(), 'src'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from chatbot.models import TaskGuide

# Defined in purchase.models.PurchaseRequest
# Defined in sales (Invoice usually refers to Invoice or Bill, assuming Sales Invoice)

guides = [
    {
        'title': 'How to create a Purchase Request',
        'keywords': 'purchase request, requisition, procurement request, preq',
        'content': 'To create a Purchase Request:\n1. Go to the Purchase Module.\n2. Navigate to "Purchase Requests".\n3. Click "Create".\n4. Select a Vendor and add items.\n5. Click "Save" and then submit for approval.',
        'permission_required': 'purchase.add_purchaserequest'
    },
    {
        'title': 'How to print an Invoice',
        'keywords': 'print invoice, download invoice, pdf invoice, bill print',
        'content': 'To print an Invoice:\n1. Go to the Sales Module (for Customer Invoices) or Purchase Module (for Vendor Bills).\n2. Open the specific Invoice/Bill.\n3. Click on the "Print" button/icon usually located in the header or logic.\n4. A PDF will be generated for download.',
        'permission_required': 'sales.view_saleorder' # Approximation, usually shared
    },
    {
        'title': 'How to create a Purchase Order',
        'keywords': 'create po, making purchase order, buy items, procurement, purchase order',
        'content': 'To create a Purchase Order:\n1. Go to the Purchase Module.\n2. Click "Create" button.\n3. Select a Vendor.\n4. Add products in the "Products" tab.\n5. Click "Save" and then "Confirm Order".',
        'permission_required': 'purchase.add_purchaseorder'
    },
    {
        'title': 'How to create a Sales Order',
        'keywords': 'sell items, create quote, sales order, invoice, quotation',
        'content': 'To create a Sales Order:\n1. Go to the Sales Module.\n2. Click "Create".\n3. Select a Customer.\n4. Add items to sell.\n5. Confirm the quotation to convert it to a Sales Order.',
        'permission_required': 'sales.add_saleorder'
    },
     {
        'title': 'How to check Stock Level',
        'keywords': 'stock, inventory, quantity, on hand, check stock',
        'content': 'To check stock levels:\n1. Go to the Inventory Module.\n2. Click on "Products".\n3. Select a product to view its "On Hand" quantity.',
        'permission_required': 'inventory.view_product'
    },
    {
        'title': 'General Help',
        'keywords': 'help, support, contact, assistance',
        'content': 'For further assistance, please contact the IT department at support@example.com.',
        'permission_required': ''
    }
]

print("Seeding Task Guides...")
for g in guides:
    obj, created = TaskGuide.objects.update_or_create(
        title=g['title'],
        defaults={
            'keywords': g['keywords'],
            'content': g['content'],
            'permission_required': g['permission_required']
        }
    )
    print(f"{'Created' if created else 'Updated'}: {g['title']}")

print("Done.")
