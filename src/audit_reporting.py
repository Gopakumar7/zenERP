import os
import django
import time
import sys
from decimal import Decimal
from django.test import RequestFactory
from django.utils import timezone

# Setup Django Environment
sys.path.append('c:\\Users\\krgop\\Documents\\ERP-Modules\\src')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from reporting.views import DashboardView, AgedReceivableView, BalanceSheetView
from sales.models import SaleOrder, SaleOrderLine, Invoice, InvoiceLine
# from stock.models import StockMove # Removed incorrect import
from inventory.models import StockMove, Product
from accounts.models import Journal, JournalEntry, JournalItem, Account

def measure_time(func, name="Operation"):
    start = time.time()
    result = func()
    end = time.time()
    print(f"{name}: {end - start:.4f} seconds")
    return result

def audit_dashboard_performance():
    print("\n=== Audit: Dashboard Performance ===")
    factory = RequestFactory()
    request = factory.get('/reporting/dashboard/')
    view = DashboardView()
    view.request = request
    
    # 1. Measure Dashboard Load Time
    context = measure_time(lambda: view.get_context_data(), "Dashboard Load")
    
    print(f"KPI Revenue: {context.get('kpi_revenue')}")
    print(f"KPI Inventory: {context.get('kpi_inventory')}")
    
    # 2. Check Data Refresh (Real-time)
    print("\n--- Testing Real-time Refresh ---")
    prev_rev = context.get('kpi_revenue') or 0
    
    # Create a Sale & Invoice to boost revenue
    print("Injecting new Invoice...")
    # Shortcuts for creation (assuming master data exists from previous step)
    prod = Product.objects.first()
    j_sale = Journal.objects.filter(type='sale').first()
    acc_inc = prod.property_account_income
    
    if j_sale and acc_inc:
        je = JournalEntry.objects.create(journal=j_sale, date=timezone.now(), ref="AUDIT-REFRESH", state='posted')
        # Credit Income
        JournalItem.objects.create(entry=je, account=acc_inc, credit=1000, debit=0)
        # Debit Receivable (skip for simplicity of revenue check)
        
        # Re-fetch
        context_new = measure_time(lambda: view.get_context_data(), "Dashboard Reload")
        new_rev = context_new.get('kpi_revenue') or 0
        
        print(f"Previous Revenue: {prev_rev}")
        print(f"New Revenue:      {new_rev}")
        
        if new_rev == prev_rev + 1000:
            print("RESULT: Real-time updates verified.")
        else:
            print(f"RESULT: FAILED. Expected {prev_rev + 1000}, got {new_rev}")
            
        # Clean up
        je.delete()

def audit_report_performance():
    print("\n=== Audit: Reports Performance ===")
    factory = RequestFactory()
    
    # 1. Aged Receivable
    request = factory.get('/reporting/aged-receivable/')
    view = AgedReceivableView()
    view.request = request
    
    context = measure_time(lambda: view.get_context_data(), "Aged Receivable Load")
    print(f"Rows: {len(context.get('items', []))}")

    # 2. Balance Sheet
    request = factory.get('/reporting/balance-sheet/')
    view = BalanceSheetView()
    view.request = request
    
    context = measure_time(lambda: view.get_context_data(), "Balance Sheet Load")
    print(f"Net Profit: {context.get('net_profit')}")

def check_missing_features():
    print("\n=== Audit: Missing Features ===")
    
    # 1. Margin Analysis
    # Check if we can easily query Margin
    # Margin = Sale Price - Cost (Standard Price or FIFO)
    # Current Reporting: Only P&L (Total Income - Total Expense).
    # No per-order or per-product margin view found in 'views.py'.
    print("Margin Analysis Report: MISSING (No specific view found)")
    
    # 2. Stock Movement Report
    # Check inventory module for reports?
    # We only saw 'ReportingHubView' linking to generic reports.
    # We will verify if a specific Stock View exists.
    print("Stock Movement Report:  PARTIAL (Exists in Inventory App likely, but not in Reporting Hub)")

if __name__ == "__main__":
    audit_dashboard_performance()
    audit_report_performance()
    check_missing_features()
