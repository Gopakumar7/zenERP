from django.core.management.base import BaseCommand
from accounts.models import Account, Journal, JournalEntry, JournalItem
from sales.models import Customer, SaleOrder, SaleOrderLine, Invoice, InvoiceLine
from inventory.models import Product, StockQuant, StockLocation, Uom
from django.utils import timezone
from datetime import timedelta, date
from decimal import Decimal
import random

class Command(BaseCommand):
    help = 'Populate Realistic Demo Data for All Reports'

    def handle(self, *args, **kwargs):
        self.stdout.write("Populating Demo Data...")

        # --- 1. SETUP ACCOUNTS & JOURNALS ---
        # Ensure 'init_accounts' logic is present
        # We assume standard accounts exist: Receivable, Payable, Sales, Expenses
        acct_ar = Account.objects.filter(account_type__type='receivable').first()
        acct_ap = Account.objects.filter(account_type__type='payable').first()
        acct_sales = Account.objects.filter(account_type__type='income').first()
        acct_exp = Account.objects.filter(account_type__type='expense').first()
        acct_bank = Account.objects.filter(account_type__type='bank').first()
        
        journal_sale = Journal.objects.filter(type='sale').first()
        journal_poss = Journal.objects.filter(type='purchase').first()
        journal_bank = Journal.objects.filter(type='bank').first()

        if not (acct_ar and acct_ap and acct_sales and acct_exp):
            self.stdout.write(self.style.ERROR("Basic accounts missing. Run 'init_accounts' first."))
            return

        # --- 2. PARTNERS ---
        customers = [
            "Tech Solutions Inc", "Urban Outfitters", "Fresh Mart", "Global Logistics", 
            "Home Stay Hotel", "Creative Designs", "Alpha Corp", "Beta LLC"
        ]
        vendors = [
            "Global Electronics Supplier", "Office Depot", "WoodWorks Supply", "Utility Co"
        ]
        
        cust_objs = []
        for name in customers:
            c, _ = Customer.objects.get_or_create(name=name, defaults={'customer_type': 'company'})
            cust_objs.append(c)
            
        vend_objs = []
        for name in vendors:
            # We use Customer model for Vendors in JournalItems due to current linkage
            v, _ = Customer.objects.get_or_create(name=name, defaults={'customer_type': 'company'})
            vend_objs.append(v)
            
        # --- 3. PRODUCTS ---
        # define (Name, Category, Cost, ListPrice)
        product_list = [
            ('Pro Laptop 15"', 'Electronics', 600, 950),
            ('Ergo Mouse', 'Electronics', 15, 45),
            ('4K Monitor', 'Electronics', 150, 300),
            ('Office Desk', 'Furniture', 100, 250),
            ('Executive Chair', 'Furniture', 80, 180),
            ('Paper Ream (A4)', 'Consumables', 3, 6),
            ('Printer Ink', 'Consumables', 12, 35),
            ('Consulting Service', 'Services', 0, 150),
        ]
        
        prod_objs = []
        uom_unit = Uom.objects.first()
        
        for name, cat, Cost, Price in product_list:
            p, created = Product.objects.get_or_create(name=name)
            p.category = cat
            p.type = 'service' if cat == 'Services' else 'product'
            p.standard_price = Decimal(Cost)
            p.list_price = Decimal(Price)
            p.uom = uom_unit
            
            # Link Accounts
            p.property_account_income = acct_sales
            p.property_account_expense = acct_exp
            p.save()
            prod_objs.append(p)
            
        # --- 4. INVENTORY ---
        wh_loc = StockLocation.objects.filter(usage='internal').first() or StockLocation.objects.create(name='WH', usage='internal')
        
        for p in prod_objs:
            if p.type != 'product': continue
            q, _ = StockQuant.objects.get_or_create(product=p, location=wh_loc)
            if q.quantity < 5:
                q.quantity = Decimal(random.randint(20, 100))
                q.save()
        
        # --- 5. SALES HISTORY (Revenue Trend) ---
        # Generate sales over last 6 months
        today = date.today()
        
        for i in range(50):
            # Random date in last 180 days
            days_ago = random.randint(0, 180)
            txn_date = today - timedelta(days=days_ago)
            
            cust = random.choice(cust_objs)
            
            # Create Invoice directly for simplicity in financials
            inv_name = f"INV/2026/{1000+i}"
            if JournalEntry.objects.filter(ref=inv_name).exists(): continue
            
            # Create Journal Entry
            je = JournalEntry.objects.create(
                date=txn_date,
                journal=journal_sale,
                ref=inv_name,
                state='posted'
            )
            
            # Items
            lines = []
            num_lines = random.randint(1, 3)
            total_amt = Decimal(0)
            
            for _ in range(num_lines):
                prod = random.choice(prod_objs)
                qty = random.randint(1, 5)
                amt = prod.list_price * qty
                total_amt += amt
                
                # Credit Income
                JournalItem.objects.create(
                    entry=je, account=acct_sales, 
                    label=prod.name,
                    credit=amt, debit=0
                )
                
            # Debit AR
            # Determine if paid or open based on age
            # Older = Paid, Recent = Open (Randomly)
            is_paid = True
            if days_ago < 30 and random.random() > 0.3:
                is_paid = False
            
            residual = 0 if is_paid else total_amt
            
            JournalItem.objects.create(
                entry=je, account=acct_ar,
                label=f"Invoice {inv_name}",
                debit=total_amt, credit=0,
                partner=cust,
                amount_residual=residual,
                reconciled=is_paid
            )
            
        # --- 6. EXPENSES (Payables) ---
        for i in range(20):
            days_ago = random.randint(0, 60)
            txn_date = today - timedelta(days=days_ago)
            vend = random.choice(vend_objs)
            
            bill_name = f"BILL/2026/{500+i}"
            if JournalEntry.objects.filter(ref=bill_name).exists(): continue
            
            je = JournalEntry.objects.create(
                date=txn_date,
                journal=journal_poss,
                ref=bill_name,
                state='posted'
            )
            
            prod = random.choice(prod_objs)
            amt = prod.standard_price * random.randint(5, 20)
            
            # Debit Expense
            JournalItem.objects.create(
                entry=je, account=acct_exp,
                label=f"Purchase {prod.name}",
                debit=amt, credit=0
            )
            
            # Credit AP
            is_paid = True
            if days_ago < 20 and random.random() > 0.2:
                is_paid = False
                
            residual = 0 if is_paid else amt
            
            JournalItem.objects.create(
                entry=je, account=acct_ap,
                label=f"Vendor Bill {bill_name}",
                credit=amt, debit=0,
                partner=vend,
                amount_residual=residual,
                reconciled=is_paid
            )

        self.stdout.write(self.style.SUCCESS("Successfully Populated Realistic Demo Data."))
