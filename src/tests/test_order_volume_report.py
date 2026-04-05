from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from datetime import date, datetime
from decimal import Decimal
from django.db.models import Sum

from sales.models import Customer, SaleOrder, SaleOrderLine, Invoice, InvoiceLine
from inventory.models import Product, Uom, StockLocation
from accounts.models import Account, AccountType, Tax, Journal

class OrderVolumeReportTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.dashboard_url = reverse('reporting:reporting_dashboard')
        self.today = date.today()
        self.current_year = self.today.year

        # --- Setup Inventory ---
        self.uom_unit, _ = Uom.objects.get_or_create(name="Unit", ratio=1.0)
        
        self.prod_a = Product.objects.create(
            name="Product A", 
            standard_price=Decimal('100.00'), 
            type='product',
            uom=self.uom_unit
        )
        self.prod_b = Product.objects.create(
            name="Product B", 
            standard_price=Decimal('200.00'), 
            type='product',
            uom=self.uom_unit
        )

        # --- Setup Accounts & Taxes ---
        self.type_income, _ = AccountType.objects.get_or_create(name="Income", code="income", type="income")
        self.acc_income = Account.objects.create(name="Sales", code="4000", account_type=self.type_income)
        self.prod_a.property_account_income = self.acc_income
        self.prod_a.save()
        self.prod_b.property_account_income = self.acc_income
        self.prod_b.save()

        # --- Setup Customer ---
        self.customer = Customer.objects.create(name="Test Customer")

    def test_order_volume_kpi(self):
        """
        Verify kpi_orders counts both confirmed SaleOrders and standalone Invoices.
        """
        # 1. Confirmed Sale Order
        so = SaleOrder.objects.create(customer=self.customer, state='sale')
        so.date_order = timezone.now() # Ensure it's in range
        so.save()
        SaleOrderLine.objects.create(order=so, product=self.prod_a, quantity=5, price_unit=Decimal('100.00'))

        # 2. Standalone Posted Invoice
        inv = Invoice.objects.create(customer=self.customer, state='posted', origin='')
        inv.date_invoice = timezone.now()
        inv.save()
        InvoiceLine.objects.create(invoice=inv, product=self.prod_b, quantity=2, price_unit=Decimal('200.00'))

        # 3. Draft Sale Order (Should NOT be counted)
        so_draft = SaleOrder.objects.create(customer=self.customer, state='draft')
        
        # 4. Invoice with Origin (Should NOT be counted to avoid double counting with SO)
        inv_with_origin = Invoice.objects.create(customer=self.customer, state='posted', origin='SO001')

        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 200)
        
        # We expect 2 orders: 1 SO and 1 Standalone Invoice
        self.assertEqual(response.context['kpi_orders'], 2)

    def test_top_products_volume(self):
        """
        Verify top_products (Inventory Movers) calculates volumes correctly.
        """
        # Product A: 10 units via SO + 5 units via standalone Invoice = 15 units
        so = SaleOrder.objects.create(customer=self.customer, state='sale')
        so.date_order = timezone.now()
        so.save()
        SaleOrderLine.objects.create(order=so, product=self.prod_a, quantity=10, price_unit=Decimal('100.00'))

        inv = Invoice.objects.create(customer=self.customer, state='posted', origin='')
        inv.date_invoice = timezone.now()
        inv.save()
        InvoiceLine.objects.create(invoice=inv, product=self.prod_a, quantity=5, price_unit=Decimal('100.00'))

        # Product B: 8 units via SO
        so2 = SaleOrder.objects.create(customer=self.customer, state='sale')
        so2.date_order = timezone.now()
        so2.save()
        SaleOrderLine.objects.create(order=so2, product=self.prod_b, quantity=8, price_unit=Decimal('200.00'))

        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 200)
        
        top_products = response.context['top_products']
        
        # Product A should be first (Total Val: 15 * 100 = 1500, vs B: 8 * 200 = 1600)
        # Wait, the sorting is by total_val (Line 322 in views.py)
        # Product A: 15 * 100 = 1500
        # Product B: 8 * 200 = 1600
        # So Product B should be first.
        
        self.assertEqual(top_products[0]['product__name'], "Product B")
        self.assertEqual(top_products[0]['total_qty'], 8)
        
        self.assertEqual(top_products[1]['product__name'], "Product A")
        self.assertEqual(top_products[1]['total_qty'], 15)
