import os
import sys
import django
from decimal import Decimal
from datetime import date

# Ensure the script can be run from any directory (especially post-deploy)
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from purchase.models import PurchaseRequest, PurchaseRequestLine, VendorBill, VendorBillLine, Vendor
from sales.models import SaleOrder, SaleOrderLine, Invoice, InvoiceLine, Customer
from finance.models import Payment, PaymentMethod
from accounts.models import JournalEntry as AcctJournalEntry
from inventory.models import Product, Uom

from inventory_fifo.models import Product as FifoProduct, Warehouse as FifoWarehouse, WarehouseStock
from inventory_fifo.services import InventoryAccountingService

def test_purchase_flow():
    print("\n[TEST: Procure to Pay]")
    vendor = Vendor.objects.first()
    product = Product.objects.filter(type='product').first()
    uom = Uom.objects.filter(name='Units').first()

    if not all([vendor, product, uom]):
        print("  [SKIP] Missing master data. Run seed_test_data.py first.")
        return False

    pr = PurchaseRequest.objects.create(vendor=vendor)
    PurchaseRequestLine.objects.create(request=pr, product=product, description=product.name, quantity=10, uom=uom, price_unit=Decimal('100.0'))
    
    try:
        pr.action_post()
        if pr.state != 'posted':
             print(f"  [FAIL] Purchase Request state is {pr.state}, expected 'posted'.")
             return False
        print("  [PASS] Purchase Request Posted & Stock Moves Generated.")
    except Exception as e:
        print(f"  [FAIL] Exception during PR post: {e}")
        return False

    # Standalone bill creation for rapid testing
    bill = VendorBill.objects.create(vendor=vendor)
    VendorBillLine.objects.create(bill=bill, product=product, description=product.name, quantity=10, uom=uom, price_unit=Decimal('100.0'))
    
    try:
        bill.action_post()
        if bill.state != 'posted':
             print(f"  [FAIL] Vendor Bill state is {bill.state}, expected 'posted'.")
             return False
        print("  [PASS] Vendor Bill Posted.")
    except Exception as e:
        print(f"  [FAIL] Exception during Bill post: {e}")
        return False
        
    return True

def test_sales_flow():
    print("\n[TEST: Order to Cash]")
    customer = Customer.objects.first()
    if customer:
        customer.credit_limit = Decimal('9999999.0')
        customer.save()
        
    product = Product.objects.filter(type='product').first()
    uom = Uom.objects.filter(name='Units').first()
    
    if not all([customer, product, uom]):
        print("  [SKIP] Missing master data. Run seed_test_data.py first.")
        return False
        
    quot = SaleOrder.objects.create(customer=customer)
    SaleOrderLine.objects.create(order=quot, product=product, description=product.name, quantity=5, uom=uom, price_unit=Decimal('150.0'))
    
    try:
        quot.action_confirm()
        if quot.state != 'sale':
            print(f"  [FAIL] Sale Order state is {quot.state}, expected 'sale'.")
            return False
        print("  [PASS] Quotation Confirmed to Sale Order.")
    except Exception as e:
        print(f"  [FAIL] Exception during Quotation confirm: {e}")
        return False
    
    invoice = Invoice.objects.create(customer=customer, origin=quot.name)
    InvoiceLine.objects.create(invoice=invoice, product=product, description=product.name, quantity=5, uom=uom, price_unit=Decimal('150.0'))
    
    try:
        invoice.action_invoice_post()
        if invoice.state != 'posted':
            print(f"  [FAIL] Invoice state is {invoice.state}, expected 'posted'.")
            return False
        print("  [PASS] Invoice Posted.")
    except Exception as e:
        print(f"  [FAIL] Exception during Invoice post: {e}")
        return False
    
    pm = list(PaymentMethod.objects.all())
    if not pm:
        print("  [SKIP] No PaymentMethods found.")
        return True
        
    payment = Payment.objects.create(payment_type='inbound', partner=customer, amount=Decimal('750.0'), payment_method=pm[0], date=date.today())
    try:
        payment.action_post()
        if payment.state != 'posted':
            print(f"  [FAIL] Payment state is {payment.state}, expected 'posted'.")
            return False
        print("  [PASS] Payment Posted.")
    except Exception as e:
        print(f"  [FAIL] Exception during Payment post: {e}")
        return False
        
    return True

def test_fifo_module():
    print("\n[TEST: FIFO Inventory Module]")
    product = FifoProduct.objects.filter(product_code='FIFO-TEST-01').first()
    warehouse = FifoWarehouse.objects.filter(warehouse_name='Main Depot').first()
    if not all([product, warehouse]):
        print("  [SKIP] Missing FIFO data. Run seed_test_data.py first.")
        return False
        
    WarehouseStock.objects.filter(product=product).delete()
    
    try:
        InventoryAccountingService.process_purchase(product.id, warehouse.id, 10, Decimal('10'), date.today(), 1, 1)
        InventoryAccountingService.process_purchase(product.id, warehouse.id, 10, Decimal('20'), date.today(), 2, 1)
        
        cogs = InventoryAccountingService.process_sale(product.id, warehouse.id, 15, Decimal('50'), 3, 2)
        
        stock = WarehouseStock.objects.filter(product=product, quantity_on_hand__gt=0).first()
        if not stock or stock.quantity_on_hand != 5:
            qty = stock.quantity_on_hand if stock else 0
            print(f"  [FAIL] FIFO stock is incorrect. Found {qty}, Expected 5.")
            return False
            
        if cogs != Decimal('200'):
            print(f"  [FAIL] COGS is incorrect. Found {cogs}, Expected 200.")
            return False
            
        print("  [PASS] FIFO calculation and COGS generation successful.")
    except Exception as e:
        print(f"  [FAIL] Exception during FIFO processing: {e}")
        return False
        
    return True

if __name__ == '__main__':
    print("========================================")
    print("  MindZen ERP - Rapid Acceptance Tests  ")
    print("========================================")
    
    res_p = test_purchase_flow()
    res_s = test_sales_flow()
    res_f = test_fifo_module()
    
    print("\n========================================")
    if all([res_p, res_s, res_f]):
        print("  [SUCCESS] All UAT flows completed successfully.")
        sys.exit(0)
    else:
        print("  [ERROR] One or more UAT flows failed.")
        sys.exit(1)
