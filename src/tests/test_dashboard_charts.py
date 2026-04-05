from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from datetime import date
from decimal import Decimal

from accounts.models import Account, AccountType, Journal, JournalItem, JournalEntry
from sales.models import Customer
from inventory.models import Product, StockQuant, StockLocation, Uom
from core.models import CompanyConfiguration

class DashboardChartTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.dashboard_url = reverse('reporting:reporting_dashboard')
        self.today = date.today()
        self.current_year = self.today.year

        # --- Setup Accounts ---
        self.type_income = AccountType.objects.create(name="Income", code="income", type="income")
        self.type_expense = AccountType.objects.create(name="Expense", code="expense", type="expense")
        self.type_receivable = AccountType.objects.create(name="Receivable", code="receivable", type="receivable")
        
        self.account_income = Account.objects.create(name="Sales Income", code="400000", account_type=self.type_income)
        self.account_expense = Account.objects.create(name="Office Expense", code="600000", account_type=self.type_expense)
        self.account_receivable = Account.objects.create(name="Account Receivable", code="120000", account_type=self.type_receivable)
        
        self.journal_sales = Journal.objects.create(name="Sales Journal", code="INV", type="sale")
        self.journal_gen = Journal.objects.create(name="General", code="MISC", type="general")

        # --- Setup Inventory ---
        self.uom_unit = Uom.objects.create(name="Unit", category=None, ratio=1.0)
        self.loc_internal = StockLocation.objects.create(name="Stock", usage="internal")
        
        self.prod_laptop = Product.objects.create(
            name="Laptop", 
            category="Electronics", 
            standard_price=Decimal('1000.00'), 
            type='product',
            uom=self.uom_unit
        )
        self.prod_chair = Product.objects.create(
            name="Chair", 
            category="Furniture", 
            standard_price=Decimal('50.00'), 
            type='product',
            uom=self.uom_unit
        )

        # --- Setup Customers ---
        self.customer1 = Customer.objects.create(name="Customer A")
        self.customer2 = Customer.objects.create(name="Customer B")

    def test_finance_chart_data(self):
        """
        Verify Finance Chart (Income vs Expense) aggregates correctly by month.
        """
        # Create Income Entry in Current Year, Month 1 (Jan)
        date_jan = date(self.current_year, 1, 15)
        entry1 = JournalEntry.objects.create(name="INV/2025/001", date=date_jan, journal=self.journal_sales, state='posted')
        
        # Income (Credit)
        JournalItem.objects.create(entry=entry1, account=self.account_income, credit=Decimal('500.00'), debit=0)
        # Receivable (Debit)
        JournalItem.objects.create(entry=entry1, account=self.account_receivable, debit=Decimal('500.00'), credit=0)

        # Create Expense Entry in Current Year, Month 2 (Feb)
        date_feb = date(self.current_year, 2, 20)
        entry2 = JournalEntry.objects.create(name="BILL/2025/001", date=date_feb, journal=self.journal_gen, state='posted')
        
        # Expense (Debit)
        JournalItem.objects.create(entry=entry2, account=self.account_expense, debit=Decimal('100.00'), credit=0)
        # Cash/Bank (Credit) - simplified
        JournalItem.objects.create(entry=entry2, account=self.account_receivable, credit=Decimal('100.00'), debit=0)

        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 200)
        
        # Check Context
        income_data = response.context['chart_finance_income']
        expense_data = response.context['chart_finance_expense']
        labels = response.context['chart_finance_labels']

        # Jan (Index 0) should have 500 income
        self.assertEqual(income_data[0], 500.0)
        self.assertEqual(expense_data[0], 0.0)
        
        # Feb (Index 1) should have 100 expense
        self.assertEqual(income_data[1], 0.0)
        self.assertEqual(expense_data[1], 100.0)

    def test_stock_chart_data(self):
        """
        Verify Stock Chart (Inventory Value by Category).
        """
        # Add Stock Quants
        # Laptop: 10 units @ 1000 = 10,000 (Electronics)
        StockQuant.objects.update_or_create(product=self.prod_laptop, location=self.loc_internal, defaults={'quantity': 10})
        
        # Chair: 20 units @ 50 = 1,000 (Furniture)
        StockQuant.objects.update_or_create(product=self.prod_chair, location=self.loc_internal, defaults={'quantity': 20})
        
        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 200)
        
        labels = response.context['chart_stock_labels']
        data = response.context['chart_stock_data']
        
        # Verify Electronics
        self.assertIn("Electronics", labels)
        elec_idx = labels.index("Electronics")
        self.assertEqual(data[elec_idx], 10000.0)
        
        # Verify Furniture
        self.assertIn("Furniture", labels)
        furn_idx = labels.index("Furniture")
        self.assertEqual(data[furn_idx], 1000.0)

    def test_customer_chart_data(self):
        """
        Verify Customer Chart (Top Customers by Sales Volume).
        """
        # Customer A Purchase: 1000
        date_today = date(self.current_year, 3, 10)
        entry1 = JournalEntry.objects.create(name="INV/CUST1", date=date_today, journal=self.journal_sales, state='posted')
        
        # Receivable (Debit) holds the Customer reference and Amount
        JournalItem.objects.create(
            entry=entry1, 
            account=self.account_receivable, 
            debit=Decimal('1000.00'), 
            credit=0,
            partner=self.customer1
        )
        
        # Customer B Purchase: 500
        entry2 = JournalEntry.objects.create(name="INV/CUST2", date=date_today, journal=self.journal_sales, state='posted')
        JournalItem.objects.create(
            entry=entry2, 
            account=self.account_receivable, 
            debit=Decimal('500.00'), 
            credit=0,
            partner=self.customer2
        )
        
        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 200)
        
        labels = response.context['chart_customer_labels']
        data = response.context['chart_customer_data']
        
        # Should be ordered descending
        self.assertEqual(labels[0], "Customer A")
        self.assertEqual(data[0], 1000.0)
        
        self.assertEqual(labels[1], "Customer B")
        self.assertEqual(data[1], 500.0)
