
import os
import django
import sys
from decimal import Decimal
from django.utils import timezone
from django.test import TestCase, Client
from django.urls import reverse

# Setup Django for standalone run if needed
if __name__ == "__main__":
    sys.path.append('c:\\Users\\krgop\\Documents\\ERP-Modules\\src')
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    django.setup()

from accounts.models import Account, AccountType, Journal, JournalEntry, JournalItem, Tax
from purchase.models import PurchaseOrder, PurchaseOrderLine, Vendor
from sales.models import SaleOrder, SaleOrderLine, Customer
from inventory.models import Product, Uom

class AgedReportsTest(TestCase):
    def setUp(self):
        # 1. Account Types
        self.atype_asset, _ = AccountType.objects.get_or_create(code="asset", defaults={'name': "Assets", 'type': "asset"})
        self.atype_liab, _ = AccountType.objects.get_or_create(code="liab", defaults={'name': "Liabilities", 'type': "liability"})
        self.atype_inc, _ = AccountType.objects.get_or_create(code="income", defaults={'name': "Income", 'type': "income"})
        self.atype_recv, _ = AccountType.objects.get_or_create(code="receivable", defaults={'name': "Receivable", 'type': "receivable"})
        self.atype_pay, _ = AccountType.objects.get_or_create(code="payable", defaults={'name': "Payable", 'type': "payable"})

        # 2. Accounts
        self.acc_recv, _ = Account.objects.get_or_create(code="110000", defaults={'name': "Receivable", 'account_type': self.atype_recv})
        self.acc_pay, _ = Account.objects.get_or_create(code="210000", defaults={'name': "Payable", 'account_type': self.atype_pay})
        self.acc_sales, _ = Account.objects.get_or_create(code="400000", defaults={'name': "Sales", 'account_type': self.atype_inc})
        
        # 3. Journals
        self.j_sale, _ = Journal.objects.get_or_create(code="SALE", defaults={'name': "Sales", 'type': "sale"})
        self.j_purchase, _ = Journal.objects.get_or_create(code="PURCH", defaults={'name': "Purchase", 'type': "purchase"})
        self.j_cash, _ = Journal.objects.get_or_create(code="CASH", defaults={'name': "Cash", 'type': "cash"})

        # 4. Payment Method
        from finance.models import PaymentMethod
        self.acc_cash, _ = Account.objects.get_or_create(code="100000", defaults={'name': "Cash", 'account_type': self.atype_asset})
        self.pm_cash, _ = PaymentMethod.objects.get_or_create(code="cash", defaults={
            'name': "Cash",
            'type': "cash",
            'account': self.acc_cash
        })

        # 5. Sequences (Fixing potential prefix issue in test)
        from core.models import Sequence
        Sequence.objects.update_or_create(code='sale.order', defaults={'prefix': 'SO/%(year)s/', 'padding': 4})
        Sequence.objects.update_or_create(code='purchase.order', defaults={'prefix': 'PO/%(year)s/', 'padding': 4})

        # 6. Partners
        self.customer, _ = Customer.objects.get_or_create(name="Test Customer", defaults={
            'property_account_receivable': self.acc_recv
        })
        self.vendor, _ = Vendor.objects.get_or_create(name="Test Vendor", defaults={
            'property_account_payable': self.acc_pay
        })

        # 7. Product
        self.acc_stock, _ = Account.objects.get_or_create(code="100100", defaults={'name': "Stock", 'account_type': self.atype_asset})
        self.acc_expense, _ = Account.objects.get_or_create(code="600000", defaults={'name': "COGS", 'account_type': self.atype_pay}) # Or expense type
        # Fix expense type if needed, but for now just ensure it's set
        atype_exp, _ = AccountType.objects.get_or_create(code="expense", defaults={'name': "Expenses", 'type': "expense"})
        self.acc_expense.account_type = atype_exp
        self.acc_expense.save()

        self.uom, _ = Uom.objects.get_or_create(name="Unit")
        self.product, _ = Product.objects.get_or_create(name="Test Product", defaults={
            'standard_price': Decimal('100.00'),
            'list_price': Decimal('200.00'),
            'uom': self.uom,
            'property_account_income': self.acc_sales,
            'property_account_expense': self.acc_expense,
            'property_account_stock': self.acc_stock
        })

        self.client = Client()

    def test_aged_receivable_flow(self):
        print("\n--- Testing Aged Receivable Flow ---")
        
        # 1. Create Sale Order
        so = SaleOrder.objects.create(customer=self.customer, customer_name=self.customer.name)
        SaleOrderLine.objects.create(order=so, product=self.product, quantity=1, price_unit=Decimal('200.00'))
        so.save()
        
        # 2. Confirm SO (Creates Journal Entry)
        so.action_confirm()
        self.assertEqual(so.state, 'sale')
        
        # 3. Check Aged Receivable Report (Backend Logic check via View context)
        response = self.client.get(reverse('reporting:aged_receivable'))
        self.assertEqual(response.status_code, 200)
        items = response.context['items']
        
        # Verify SO appears in report
        so_item = next((item for item in items if item['ref'] == so.name), None)
        self.assertIsNotNone(so_item, f"Sale Order {so.name} should be in Aged Receivables")
        self.assertEqual(so_item['amount_residual'], Decimal('200.00'))
        
        print(f" [PASS] Confirmed SO {so.name} appears in report with residual 200.00")

        # 4. Register Payment (Full)
        so.register_payment(payment_method_code='cash')
        self.assertEqual(so.state, 'paid')
        
        # 5. Check Aged Receivable Report again
        response = self.client.get(reverse('reporting:aged_receivable'))
        items = response.context['items']
        so_item_after = next((item for item in items if item['ref'] == so.name), None)
        self.assertIsNone(so_item_after, f"Paid Sale Order {so.name} should NOT be in Aged Receivables")
        
        print(f" [PASS] Paid SO {so.name} removed from report")

    def test_aged_payable_flow(self):
        print("\n--- Testing Aged Payable Flow ---")
        
        # 1. Create Purchase Order
        po = PurchaseOrder.objects.create(vendor=self.vendor)
        PurchaseOrderLine.objects.create(order=po, product=self.product, quantity=1, price_unit=Decimal('100.00'))
        po.save()
        
        # 2. Confirm PO
        po.state = 'purchase'
        po.save()
        self.assertEqual(po.state, 'purchase')
        
        # 3. Check Aged Payable Report
        response = self.client.get(reverse('reporting:aged_payable'))
        self.assertEqual(response.status_code, 200)
        items = response.context['items']
        
        # Verify PO appears in report
        po_item = next((item for item in items if item['ref'] == po.name), None)
        self.assertIsNotNone(po_item, f"Purchase Order {po.name} should be in Aged Payables")
        self.assertEqual(po_item['amount_residual'], Decimal('100.00'))
        
        print(f" [PASS] Confirmed PO {po.name} appears in report with residual 100.00")

        # 4. Register Payment
        po.register_payment(payment_method_code='cash')
        self.assertEqual(po.state, 'done')
        
        # 5. Check Aged Payable Report again
        response = self.client.get(reverse('reporting:aged_payable'))
        items = response.context['items']
        po_item_after = next((item for item in items if item['ref'] == po.name), None)
        self.assertIsNone(po_item_after, f"Paid Purchase Order {po.name} should NOT be in Aged Payables")
        
        print(f" [PASS] Paid PO {po.name} removed from report")

if __name__ == "__main__":
    # If run as a script
    from django.core.management import call_command
    call_command('test', 'reporting.tests_aged_reports')
