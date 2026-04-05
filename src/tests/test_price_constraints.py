from django.test import TestCase
from django.core.exceptions import ValidationError
from decimal import Decimal
from sales.models import SaleOrder, SaleOrderLine, Invoice, InvoiceLine, Customer
from inventory.models import Product, Uom
from accounts.models import Tax

class PriceConstraintTest(TestCase):
    def setUp(self):
        self.uom = Uom.objects.create(name="Unit")
        self.customer = Customer.objects.create(name="Test Customer")
        self.product = Product.objects.create(
            name="Limited Product",
            type='product',
            standard_price=Decimal('100.00'),
            minimum_cost=Decimal('150.00'), # Force min price > standard cost
            uom=self.uom
        )
        self.tax_0 = Tax.objects.create(name="No Tax", amount=0, type_tax_use='sale')

    def test_sale_order_line_min_price_strict(self):
        so = SaleOrder.objects.create(customer=self.customer)
        # Setup 10% tax
        tax_10 = Tax.objects.create(name="10% Tax", amount=10, type_tax_use='sale')
        
        line = SaleOrderLine(
            order=so,
            product=self.product,
            quantity=1,
            price_unit=Decimal('145.00'), # Below 150
        )
        # Even with 10% tax (145 * 1.1 = 159.5), it should FAIL because base 145 < 150
        with self.assertRaises(ValidationError):
            line.full_clean()
        
        print(f"\n[PASS] SaleOrderLine STRICTLY blocked price 145 (Min: 150) even with tax.")
        
        # Check valid price
        line.price_unit = Decimal('151.00')
        line.full_clean() # Should not raise
        print("[PASS] SaleOrderLine allowed price 151 (Min: 150).")

    def test_invoice_line_min_price(self):
        inv = Invoice.objects.create(customer=self.customer)
        line = InvoiceLine(
            invoice=inv,
            product=self.product,
            quantity=1,
            price_unit=Decimal('140.00'), # Below 150
        )
        
        # Checking if full_clean raises ValidationError
        with self.assertRaises(ValidationError) as cm:
            line.full_clean()
        
        print(f"[PASS] InvoiceLine blocked price 140 (Min: 150). Error: {cm.exception}")
        
        # Check valid price
        line.price_unit = Decimal('160.00')
        line.full_clean() # Should not raise
        print("[PASS] InvoiceLine allowed price 160 (Min: 150).")

    def test_standard_price_fallback(self):
        # Reset min_cost
        self.product.minimum_cost = 0
        self.product.standard_price = Decimal('100.00')
        self.product.save()
        
        so = SaleOrder.objects.create(customer=self.customer)
        # Standard fallback: standard_price (100) + tax(0) = 100
        line = SaleOrderLine(
            order=so,
            product=self.product,
            quantity=1,
            price_unit=Decimal('90.00'), # Below 100
        )
        
        with self.assertRaises(ValidationError):
            line.full_clean()
        print("[PASS] Fallback to Standard Price worked (Blocked 90 vs 100).")
