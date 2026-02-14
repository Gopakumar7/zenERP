from django.test import TestCase, Client
from django.utils import timezone
from decimal import Decimal
from purchase.models import Vendor, PurchaseOrder, PurchaseOrderLine, GoodsReceipt, VendorBill, VendorBillLine
from inventory.models import Product, StockLocation, Uom, StockMove, StockQuant
from accounts.models import Account, AccountType, Journal, JournalItem, Tax
from core.models import CompanyConfiguration

class PurchaseProcessExplanationTest(TestCase):
    def setUp(self):
        # 1. Setup Accounts (Perpetual Inventory Config)
        self.type_asset = AccountType.objects.create(name="Current Assets", code="asset", type="asset")
        self.type_liability = AccountType.objects.create(name="Liabilities", code="liability", type="liability")
        self.type_expense = AccountType.objects.create(name="Expenses", code="expense", type="expense")
        self.type_payable = AccountType.objects.create(name="Payable", code="payable", type="payable")
        
        # Accounts
        self.acc_stock = Account.objects.create(name="Stock Valuation", code="101000", account_type=self.type_asset)
        self.acc_stock_input = Account.objects.create(name="Stock Interim (Received)", code="101001", account_type=self.type_liability)
        self.acc_payable = Account.objects.create(name="Vendor Payable", code="200000", account_type=self.type_payable)
        self.acc_tax_input = Account.objects.create(name="Input Tax (VAT)", code="102000", account_type=self.type_asset)
        
        # Journals
        self.journal_stock = Journal.objects.create(name="Stock Journal", code="STK", type="general")
        self.journal_bill = Journal.objects.create(name="Vendor Bills", code="BILL", type="purchase")
        
        # Vendor Config
        self.vendor = Vendor.objects.create(
            name="Test Vendor", 
            property_account_payable=self.acc_payable
        )
        
        # Tax
        self.tax_15 = Tax.objects.create(
            name="VAT 15%", 
            type_tax_use='purchase', 
            amount=15, 
            account=self.acc_tax_input
        )
        
        # Product Config (Perpetual Inventory)
        # IMPORTANT: For the Bill to clear the Stock Interim account, 
        # the Product's 'Expense Account' must be set to 'Stock Interim'.
        self.uom_unit = Uom.objects.create(name="Unit", ratio=1.0)
        self.product = Product.objects.create(
            name="Test Product", 
            type='product', 
            standard_price=Decimal('100.00'), # Cost
            uom=self.uom_unit,
            property_account_stock=self.acc_stock,
            property_account_stock_in=self.acc_stock_input, # Used by GRN (Credit)
            property_account_expense=self.acc_stock_input   # Used by Bill (Debit) -> Clears Interim
        )

    def test_purchase_lifecycle(self):
        print("\n--- Starting Purchase Process Test ---")
        
        # Step 1: Create PO
        po = PurchaseOrder.objects.create(vendor=self.vendor)
        line = PurchaseOrderLine.objects.create(
            order=po, 
            product=self.product, 
            quantity=10, 
            price_unit=Decimal('100.00')
        )
        print(f"1. PO Created: {po.name} for 10 units @ 100.00")
        
        # Step 2: Confirm PO (Generates GRN)
        # Logic mimics src/purchase/admin.py -> process_action (confirm)
        po.state = 'purchase'
        po.save()
        
        # Trigger GRN Creation (Admin Action Logic)
        grn, created = GoodsReceipt.objects.get_or_create(purchase_order=po)
        grn.generate_moves() # Trigger moves
        print(f"2. PO Confirmed. GRN Created: {grn.name}")
        
        moves = StockMove.objects.filter(name=f"GRN {grn.name}")
        self.assertEqual(moves.count(), 1)
        self.assertEqual(moves.first().state, 'draft')
        print("   - Draft Stock Move created (Expected/Incoming).")
        
        # Step 3: Validate GRN (Process Receipt)
        grn.process_receipt()
        print(f"3. GRN Validated.")
        
        # Verify Stock Move Done
        moves = StockMove.objects.filter(name=f"GRN {grn.name}")
        self.assertEqual(moves.first().state, 'done')
        
        # Verify Inventory Impact
        quant = StockQuant.objects.filter(product=self.product, location__usage='internal').first()
        qty_on_hand = quant.quantity if quant else 0
        self.assertEqual(qty_on_hand, 10)
        print(f"   - Inventory Updated: {qty_on_hand} units on hand.")
        
        # Verify Accounting (Stock Valuation)
        # Should be: Dr Stock (Asset) 1000, Cr Stock Interim (Liability) 1000
        valuation_items = JournalItem.objects.filter(entry__ref__contains=f"{grn.name}")
        self.assertTrue(valuation_items.exists())
        print("   - Stock Valuation Entry Created:")
        for item in valuation_items:
            print(f"     * {item.account.name}: Dr {item.debit} | Cr {item.credit}")
            
        stock_debit = valuation_items.filter(account=self.acc_stock).first()
        interim_credit = valuation_items.filter(account=self.acc_stock_input).first()
        self.assertEqual(stock_debit.debit, 1000.00)
        self.assertEqual(interim_credit.credit, 1000.00)
        
        # Step 4: Create Vendor Bill
        bill = VendorBill.objects.create(purchase_order=po, vendor=self.vendor, vendor_reference="INV-12345")
        # In real app, lines are auto-created from PO to Bill mapping. Here we do manually for test.
        bill_line = VendorBillLine.objects.create(
            bill=bill, 
            product=self.product, 
            quantity=10, 
            price_unit=Decimal('100.00')
        )
        bill_line.taxes.add(self.tax_15)
        bill_line.compute_taxes()
        bill.save() # Updates total
        print(f"4. Vendor Bill Created: {bill.name} (Ref: INV-12345)")
        
        # Step 5: Post Bill
        bill.action_post()
        print(f"5. Bill Posted.")
        
        # Verify Accounting (Bill)
        # Should be: 
        # Dr Stock Interim (Liability) 1000 (To clear GRN credit)
        # Dr Tax In (Asset) 150
        # Cr Payable (Liability) 1150
        bill_items = JournalItem.objects.filter(entry__ref__contains=f"{bill.name}")
        print("   - Bill Journal Entry Created:")
        for item in bill_items:
            print(f"     * {item.account.name}: Dr {item.debit} | Cr {item.credit}")
        
        interim_debit = bill_items.filter(account=self.acc_stock_input).first() # Mapped via property_account_expense
        tax_debit = bill_items.filter(account=self.acc_tax_input).first()
        payable_credit = bill_items.filter(account=self.acc_payable).first()
        
        self.assertEqual(interim_debit.debit, 1000.00)
        self.assertEqual(tax_debit.debit, 150.00)
        self.assertEqual(payable_credit.credit, 1150.00)
        
        print("\n--- Explanation Summary ---")
        print("1. Inventory is updated when GRN is Validated (Step 3).")
        print("2. Stock Valuation happens at GRN (Step 3) increasing Stock Asset.")
        print("3. Tax is recorded when Bill is Posted (Step 5).")
        print("4. Vendor Liability is recorded when Bill is Posted (Step 5).")
        print("5. The interim 'Stock Received' account is zeroed out (Credited by GRN, Debited by Bill).")

