import os
import sys
import django
from decimal import Decimal
from datetime import date

# Ensure Django environment is set
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(BASE_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from purchase.models import Vendor, PurchaseRequest, PurchaseRequestLine, PurchaseOrder, PurchaseOrderLine, VendorBill, VendorBillLine
from sales.models import SaleOrder, SaleOrderLine, Invoice, InvoiceLine, Customer
from finance.models import Payment, PaymentMethod
from accounts.models import JournalItem
from inventory.models import Product, Uom

def print_result(flow_name, success, details=""):
    status = " [PASS]" if success else " [FAIL]"
    print(f"{status} {flow_name} {details}")

def run_acceptance_tests():
    print("========================================")
    print("   MindZen ERP - AWS Acceptance Tests   ")
    print("========================================")
    
    # 1. Verification Logic
    all_passed = True
    
    # Flow A: Procure to Pay (Purchase Flow)
    print("\n[UAT-1] Testing Procure to Pay Flow...")
    try:
        vendor = Vendor.objects.first() or Vendor.objects.create(name="AWS Test Vendor")
        product = Product.objects.filter(type='product').first()
        uom = Uom.objects.filter(name='Unit').first() or Uom.objects.create(name='Unit')
        
        if not all([vendor, product]):
            print(" [SKIP] Missing required Master Data.")
        else:
            pr = PurchaseRequest.objects.create(vendor=vendor)
            PurchaseRequestLine.objects.create(request=pr, product=product, quantity=10, price_unit=Decimal('100.0'))
            pr.action_post()
            
            bill = VendorBill.objects.create(vendor=vendor)
            VendorBillLine.objects.create(bill=bill, product=product, quantity=10, price_unit=Decimal('100.0'))
            bill.action_post()
            
            success = (pr.state == 'posted' and bill.state == 'posted')
            print_result("Procure-to-Pay Flow", success)
            if not success: all_passed = False
    except Exception as e:
        print_result("Procure-to-Pay Flow", False, f"Error: {e}")
        all_passed = False

    # Flow B: Order to Cash (Sales Flow)
    print("\n[UAT-2] Testing Order to Cash Flow...")
    try:
        customer = Customer.objects.first() or Customer.objects.create(name="AWS Test Customer")
        if not all([customer, product]):
            print(" [SKIP] Missing required Master Data.")
        else:
            so = SaleOrder.objects.create(customer=customer)
            SaleOrderLine.objects.create(order=so, product=product, quantity=5, price_unit=Decimal('150.0'))
            so.action_confirm()
            
            invoice = Invoice.objects.create(customer=customer, origin=so.name)
            InvoiceLine.objects.create(invoice=invoice, product=product, quantity=5, price_unit=Decimal('150.0'))
            invoice.action_invoice_post()
            
            success = (so.state == 'sale' and invoice.state == 'posted')
            print_result("Order-to-Cash Flow", success)
            if not success: all_passed = False
    except Exception as e:
        print_result("Order-to-Cash Flow", False, f"Error: {e}")
        all_passed = False

    # Flow C: Financial Integrity (Receivable/Payable)
    print("\n[UAT-3] Testing Financial Integrity...")
    try:
        items = JournalItem.objects.filter(account__account_type__type__in=['receivable', 'payable'])
        success = items.exists()
        print_result("Journal Entries Presence", success)
        if not success: all_passed = False
    except Exception as e:
        print_result("Journal Entries Presence", False, f"Error: {e}")
        all_passed = False

    print("\n========================================")
    if all_passed:
        print("   [SUCCESS] Acceptance Tests Completed ")
        return True
    else:
        print("   [ERROR] One or more UAT flows failed    ")
        return False

if __name__ == "__main__":
    if not run_acceptance_tests():
        sys.exit(1)
    sys.exit(0)
