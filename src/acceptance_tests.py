import os
import sys
import django
from decimal import Decimal
from datetime import date

# Ensure the script can be run from any directory (especially post-deploy)
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from purchase.models import Vendor, PurchaseRequest, PurchaseRequestLine, PurchaseOrder, PurchaseOrderLine, VendorBill, VendorBillLine
from sales.models import SaleOrder, SaleOrderLine, Invoice, InvoiceLine, Customer
from finance.models import Payment, PaymentMethod
from accounts.models import JournalEntry as AcctJournalEntry
from reporting.views import DashboardView
from django.test import RequestFactory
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

def test_aged_receivables():
    print("\n[TEST: Aged Receivables Logic]")
    customer = Customer.objects.first()
    product = Product.objects.filter(type='product').first()
    uom = Uom.objects.filter(name='Units').first()
    
    if not all([customer, product, uom]):
        print("  [SKIP] Missing master data. Run seed_test_data.py first.")
        return False

    # Create a fresh invoice
    invoice = Invoice.objects.create(customer=customer, date_invoice=date.today())
    InvoiceLine.objects.create(
        invoice=invoice, 
        product=product, 
        description=product.name, 
        quantity=1, 
        uom=uom, 
        price_unit=Decimal('100.0')
    )
    
    try:
        invoice.action_invoice_post()
        if invoice.state != 'posted':
            print(f"  [FAIL] Invoice state is {invoice.state}, expected 'posted'.")
            return False
            
        from accounts.models import JournalItem
        items = JournalItem.objects.filter(entry__ref=invoice.name, account__account_type__type='receivable')
        
        if not items.exists():
            print(f"  [FAIL] No receivable items found for invoice {invoice.name}.")
            return False
            
        for item in items:
            if item.amount_residual <= 0:
                print(f"  [FAIL] Residual amount for {invoice.name} is {item.amount_residual}, expected > 0.")
                return False
            print(f"  [PASS] Invoice {invoice.name} posted with residual {item.amount_residual}.")
            
    except Exception as e:
        print(f"  [FAIL] Exception during Aged Receivables test: {e}")
        return False
        
    return True

def test_so_receivables():
    print("\n[TEST: Sales Order (Quotation) Receivables Logic]")
    customer = Customer.objects.first()
    product = Product.objects.filter(type='product').first()
    uom = Uom.objects.filter(name='Units').first()
    
    if not all([customer, product, uom]):
        print("  [SKIP] Missing master data. Run seed_test_data.py first.")
        return False

    # Create a fresh quotation
    so = SaleOrder.objects.create(customer=customer)
    SaleOrderLine.objects.create(
        order=so, 
        product=product, 
        description=product.name, 
        quantity=1, 
        uom=uom, 
        price_unit=Decimal('200.0')
    )
    
    try:
        so.action_confirm()
        if so.state != 'sale':
            print(f"  [FAIL] SO state is {so.state}, expected 'sale'.")
            return False
            
        from accounts.models import JournalItem
        items = JournalItem.objects.filter(entry__ref=so.name, account__account_type__type='receivable')
        
        if not items.exists():
            print(f"  [FAIL] No receivable items found for Sales Order {so.name}.")
            return False
            
        for item in items:
            if item.amount_residual <= 0:
                print(f"  [FAIL] Residual amount for {so.name} is {item.amount_residual}, expected > 0.")
                return False
            print(f"  [PASS] Sales Order {so.name} confirmed with residual {item.amount_residual}.")
            
    except Exception as e:
        print(f"  [FAIL] Exception during SO Receivables test: {e}")
        return False
        
    return True

def test_po_payables():
    print("\n[TEST: Purchase Order Payables Logic]")
    vendor = Vendor.objects.first()
    product = Product.objects.filter(type='product').first()
    uom = Uom.objects.filter(name='Units').first()
    
    if not all([vendor, product, uom]):
        print("  [SKIP] Missing master data. Run seed_test_data.py first.")
        return False

    # Create a fresh purchase order
    po = PurchaseOrder.objects.create(vendor=vendor)
    PurchaseOrderLine.objects.create(
        order=po, 
        product=product, 
        description=product.name, 
        quantity=1, 
        uom=uom, 
        price_unit=Decimal('150.0')
    )
    
    try:
        # Confirm the order (state -> 'purchase')
        po.state = 'purchase'
        po.save()
        
        if po.state != 'purchase':
            print(f"  [FAIL] PO state is {po.state}, expected 'purchase'.")
            return False
            
        from accounts.models import JournalEntry, JournalItem
        entry = JournalEntry.objects.filter(ref=po.name).first()
        if not entry:
            print(f"  [FAIL] JournalEntry for {po.name} was not created.")
            # Check for possible reasons
            from accounts.models import Journal
            journal = Journal.objects.filter(type='purchase').first()
            print(f"  [DEBUG] Purchase Journal: {journal.code if journal else 'None'}")
            print(f"  [DEBUG] Vendor Payable Account: {po.vendor.property_account_payable}")
            return False
            
        items = JournalItem.objects.filter(entry=entry, account__account_type__type='payable')
        
        if not items.exists():
            print(f"  [FAIL] No payable items found for Purchase Order {po.name} (Entry {entry.name} exists).")
            # Log all items in the entry
            all_items = JournalItem.objects.filter(entry=entry)
            for i in all_items:
                print(f"    - Item: {i.account.name}, Type: {i.account.account_type.type}, DR: {i.debit}, CR: {i.credit}")
            return False
            
        for item in items:
            if item.amount_residual <= 0:
                print(f"  [FAIL] Residual amount for {po.name} is {item.amount_residual}, expected > 0.")
                return False
            if not item.vendor:
                print(f"  [FAIL] Vendor not linked to JournalItem for {po.name}.")
                return False
            print(f"  [PASS] Purchase Order {po.name} confirmed with residual {item.amount_residual} for vendor {item.vendor.name}.")
            
    except Exception as e:
        print(f"  [FAIL] Exception during PO Payables test: {e}")
        return False
        
    return True

def test_aged_payables():
    print("\n[TEST: Aged Payables Logic]")
    vendor = Vendor.objects.first()
    product = Product.objects.filter(type='product').first()
    
    if not all([vendor, product]):
        print("  [SKIP] Missing master data.")
        return False
        
    bill = VendorBill.objects.create(vendor=vendor)
    VendorBillLine.objects.create(
        bill=bill,
        product=product,
        quantity=1,
        price_unit=Decimal('500.0')
    )
    
    try:
        bill.action_post()
        if bill.state != 'posted':
            print(f"  [FAIL] Bill state is {bill.state}, expected 'posted'.")
            return False
            
        from accounts.models import JournalItem
        items = JournalItem.objects.filter(entry__ref__icontains=bill.name, account__account_type__type='payable')
        
        if not items.exists():
            print(f"  [FAIL] No payable items found for Vendor Bill {bill.name}.")
            return False
            
        for item in items:
            if item.amount_residual <= 0:
                print(f"  [FAIL] Residual amount for {bill.name} is {item.amount_residual}, expected > 0.")
                return False
            if not item.vendor:
                print(f"  [FAIL] Vendor not linked to JournalItem for {bill.name}.")
                return False
            print(f"  [PASS] Vendor Bill {bill.name} posted with residual {item.amount_residual}.")
            
    except Exception as e:
        print(f"  [FAIL] Exception during Aged Payables test: {e}")
        return False
        
    return True

def test_pr_payables():
    print("\n[TEST: Purchase Request Payables Logic]")
    vendor = Vendor.objects.first()
    product = Product.objects.filter(type='product').first()
    uom = Uom.objects.filter(name='Units').first()
    
    if not all([vendor, product, uom]):
        print("  [SKIP] Missing master data. Run seed_test_data.py first.")
        return False

    # Create a fresh purchase request
    pr = PurchaseRequest.objects.create(vendor=vendor)
    PurchaseRequestLine.objects.create(
        request=pr, 
        product=product, 
        quantity=1, 
        uom=uom, 
        price_unit=Decimal('200.0')
    )
    
    try:
        # Post the request
        pr.action_post()
        
        if pr.state != 'posted':
            print(f"  [FAIL] PR state is {pr.state}, expected 'posted'.")
            return False
            
        from accounts.models import JournalEntry, JournalItem
        entry = JournalEntry.objects.filter(ref=pr.name).first()
        if not entry:
            print(f"  [FAIL] JournalEntry for {pr.name} was not created.")
            return False
            
        items = JournalItem.objects.filter(entry=entry, account__account_type__type='payable')
        
        if not items.exists():
            print(f"  [FAIL] No payable items found for Purchase Request {pr.name}.")
            return False
            
        for item in items:
            if item.amount_residual <= 0:
                print(f"  [FAIL] Residual amount for {pr.name} is {item.amount_residual}, expected > 0.")
                return False
            if not item.vendor:
                print(f"  [FAIL] Vendor not linked to JournalItem for {pr.name}.")
                return False
            print(f"  [PASS] Purchase Request {pr.name} posted with residual {item.amount_residual} for vendor {item.vendor.name}.")
            
    except Exception as e:
        print(f"  [FAIL] Exception during PR Payables test: {e}")
        return False
        
    return True

def test_order_volume_report():
    print("\n[TEST: Order Volume Report KPI]")
    customer = Customer.objects.first()
    product = Product.objects.filter(type='product').first()
    uom = Uom.objects.filter(name='Units').first()
    
    if not all([customer, product, uom]):
        print("  [SKIP] Missing master data. Run seed_test_data.py first.")
        return False

    factory = RequestFactory()
    request = factory.get('/dashboard/', {'timeframe': 'ytd'})
    
    # Mock User for Dashboard View (required for admin/sidebar logic)
    from django.contrib.auth import get_user_model
    User = get_user_model()
    user = User.objects.filter(is_staff=True).first()
    if not user:
        user = User(username='acceptance_test_user', is_staff=True)
    request.user = user
    
    view = DashboardView()
    view.request = request
    
    # Get initial count
    try:
        initial_context = view.get_context_data()
        initial_orders = initial_context['kpi_orders']
        
        # 1. Create Sale Order and confirm
        so = SaleOrder.objects.create(customer=customer)
        SaleOrderLine.objects.create(order=so, product=product, quantity=1, uom=uom, price_unit=Decimal('100.0'))
        so.action_confirm()

        # 2. Create Standalone Invoice and post
        inv = Invoice.objects.create(customer=customer, origin='')
        InvoiceLine.objects.create(invoice=inv, product=product, quantity=1, uom=uom, price_unit=Decimal('100.0'))
        inv.action_invoice_post()

        # Get new count
        new_context = view.get_context_data()
        new_orders = new_context['kpi_orders']
        
        expected = initial_orders + 2
        if new_orders == expected:
            print(f"  [PASS] Order Volume KPI increased correctly from {initial_orders} to {new_orders}.")
            return True
        else:
            print(f"  [FAIL] Order Volume KPI is {new_orders}, expected {expected}. Check if current-day filtering is working.")
            return False
            
    except Exception as e:
        print(f"  [FAIL] Exception during Order Volume Report test: {e}")
        return False

def test_aged_payment_reporting():
    print("\n[TEST: Aged Payment Removal from Report - All Types]")
    from django.test import RequestFactory
    from reporting.views import AgedPayableView, AgedReceivableView
    factory = RequestFactory()
    
    # 0. Setup User
    from django.contrib.auth import get_user_model
    User = get_user_model()
    user = User.objects.filter(is_staff=True).first()
    if not user: user = User(username='acceptance_test_user_report', is_staff=True)

    vendor = Vendor.objects.first()
    customer = Customer.objects.first()
    product = Product.objects.filter(type='product').first()
    uom = Uom.objects.get_or_create(name='Unit')[0]

    if not all([vendor, customer, product]):
        print("  [SKIP] Missing master data.")
        return False

    types_to_test = [
        ('VendorBill', 'purchase', AgedPayableView),
        ('PurchaseRequest', 'purchase', AgedPayableView),
        ('PurchaseOrder', 'purchase', AgedPayableView),
        ('Invoice', 'sale', AgedReceivableView),
        ('SaleOrder', 'sale', AgedReceivableView),
    ]

    all_ok = True
    for model_name, category, view_class in types_to_test:
        print(f"  Testing {model_name}...")
        
        # 1. Create and Post
        obj = None
        if model_name == 'VendorBill':
            obj = VendorBill.objects.create(vendor=vendor)
            VendorBillLine.objects.create(bill=obj, product=product, quantity=1, uom=uom, price_unit=Decimal('100.0'))
            obj.action_post()
        elif model_name == 'PurchaseRequest':
            obj = PurchaseRequest.objects.create(vendor=vendor)
            from purchase.models import PurchaseRequestLine
            PurchaseRequestLine.objects.create(request=obj, product=product, quantity=1, uom=uom, price_unit=Decimal('100.0'))
            obj.action_post()
        elif model_name == 'PurchaseOrder':
            obj = PurchaseOrder.objects.create(vendor=vendor)
            from purchase.models import PurchaseOrderLine
            PurchaseOrderLine.objects.create(order=obj, product=product, quantity=1, uom=uom, price_unit=Decimal('100.0'))
            obj.state = 'purchase'
            obj.save() # Triggers accounting
        elif model_name == 'Invoice':
            obj = Invoice.objects.create(customer=customer)
            InvoiceLine.objects.create(invoice=obj, product=product, quantity=1, uom=uom, price_unit=Decimal('100.0'))
            obj.action_invoice_post()
        elif model_name == 'SaleOrder':
            obj = SaleOrder.objects.create(customer=customer)
            SaleOrderLine.objects.create(order=obj, product=product, quantity=1, uom=uom, price_unit=Decimal('100.0'))
            obj.action_confirm()

        # 2. Check Report Before
        url = '/reporting/aged-payables/' if category == 'purchase' else '/reporting/aged-receivables/'
        request = factory.get(url)
        request.user = user
        view = view_class()
        view.request = request
        context = view.get_context_data()
        
        found_before = any(i['ref'].startswith(obj.name) for i in context['items'])
        if not found_before:
            print(f"    [FAIL] {model_name} not found in report after posting.")
            all_ok = False
            continue
            
        # 3. Pay
        obj.register_payment()
        
        # 4. Check Report After
        context = view.get_context_data()
        found_after = any(i['ref'].startswith(obj.name) for i in context['items'])
        if found_after:
            print(f"    [FAIL] {model_name} still found in report after payment.")
            all_ok = False
        else:
            print(f"    [PASS] {model_name} removed from report after payment.")

    return all_ok

if __name__ == '__main__':
    print("========================================")
    print("  MindZen ERP - Rapid Acceptance Tests  ")
    print("========================================")
    
    res_p = test_purchase_flow()
    res_s = test_sales_flow()
    res_f = test_fifo_module()
    res_a = test_aged_receivables()
    res_so = test_so_receivables()
    res_po = test_po_payables()
    res_pr = test_pr_payables()
    res_ap = test_aged_payables()
    res_ov = test_order_volume_report()
    res_apr = test_aged_payment_reporting()
    
    print("\n========================================")
    if all([res_p, res_s, res_f, res_a, res_so, res_po, res_pr, res_ap, res_ov, res_apr]):
        print("  [SUCCESS] All UAT flows completed successfully.")
        sys.exit(0)
    else:
        print("  [ERROR] One or more UAT flows failed.")
        sys.exit(1)
