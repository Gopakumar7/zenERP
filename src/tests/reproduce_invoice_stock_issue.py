from django.test import TestCase, Client
from django.utils import timezone
from decimal import Decimal
from sales.models import Invoice, InvoiceLine, Customer
from inventory.models import Product, StockLocation, Uom, StockMove, StockQuant
from accounts.models import Account, AccountType, Journal

class InvoiceStockUpdateTest(TestCase):
    def setUp(self):
        # Accounts
        self.type_income = AccountType.objects.create(name="Income", code="income", type="income")
        self.type_receivable = AccountType.objects.create(name="Receivable", code="receivable", type="receivable")
        self.type_asset = AccountType.objects.create(name="Asset", code="asset", type="asset")
        
        self.acc_income = Account.objects.create(name="Sales Income", code="400", account_type=self.type_income)
        self.acc_receivable = Account.objects.create(name="Receivable", code="120", account_type=self.type_receivable)
        
        # Journals
        self.journal_sales = Journal.objects.create(name="Sales", code="INV", type="sale")
        
        # Inventory
        self.uom_unit = Uom.objects.create(name="Unit", ratio=1.0)
        self.loc_stock = StockLocation.objects.create(name="Stock", usage="internal")
        self.loc_cust = StockLocation.objects.create(name="Customer", usage="customer")
        
        self.product = Product.objects.create(
            name="Test Product", 
            type='product', 
            standard_price=Decimal('50.00'),
            uom=self.uom_unit,
            property_account_income=self.acc_income
        )
        
        # Add Initial Stock: 10 units
        self.quant = StockQuant.objects.create(
            product=self.product,
            location=self.loc_stock,
            quantity=Decimal('10.0')
        )
        
        self.customer = Customer.objects.create(
            name="Test Customer",
            property_account_receivable=self.acc_receivable
        )

    def test_invoice_stock_deduction(self):
        print("\n--- Starting Invoice Stock Test ---")
        
        # 1. Create Invoice
        invoice = Invoice.objects.create(customer=self.customer, type='out_invoice')
        InvoiceLine.objects.create(
            invoice=invoice,
            product=self.product,
            quantity=Decimal('1.0'),
            price_unit=Decimal('100.00')
        )
        invoice.save() # Updates total
        
        # 2. Confirm (Post) Invoice
        print(f"Initial Stock: {self.quant.quantity}")
        invoice.action_invoice_post()
        print("Invoice Posted.")
        
        # 3. Check Stock Move
        move = StockMove.objects.filter(name__contains=invoice.name).first()
        if move:
            print(f"Stock Move Found: {move.state}")
        else:
            print("No Stock Move Found!")
            
        # 4. Check Stock Quant
        self.quant.refresh_from_db()
        print(f"New Stock: {self.quant.quantity}")
        
        self.assertEqual(self.quant.quantity, Decimal('9.0'), "Stock should be reduced from 10 to 9")

