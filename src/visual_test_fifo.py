import asyncio
import os
import sys
import django
import requests
from decimal import Decimal
from datetime import date
from playwright.async_api import async_playwright

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from inventory_fifo.models import Product, ProductAccount, Warehouse, WarehouseStock, InventoryTransaction, ProductLot
from inventory_fifo.services import InventoryAccountingService

BASE_URL = "http://127.0.0.1:8000"
USERNAME = "admin"
PASSWORD = "admin"

async def show_step(page, label):
    print(f"\n>>> {label}")
    safe = label.replace("`", "").replace("'", "\\'")
    await page.evaluate(f"""
        (() => {{
            const old = document.getElementById('_step_b');
            if (old) old.remove();
            const d = document.createElement('div');
            d.id = '_step_b';
            d.innerText = 'STEP: {safe}';
            Object.assign(d.style, {{
                position: 'fixed', top: '12px', right: '12px', zIndex: '2147483647',
                background: 'linear-gradient(135deg,#e65100,#ef6c00)',
                color: '#fff', padding: '10px 18px', borderRadius: '8px',
                font: 'bold 15px Segoe UI,sans-serif',
                boxShadow: '0 4px 16px rgba(0,0,0,.4)', pointerEvents: 'none',
            }});
            document.body.appendChild(d);
            setTimeout(() => d && d.remove(), 5000);
        }})()
    """)
    await page.wait_for_timeout(1000)

def setup_test_data():
    print("--- Setting up Master Data for Visual Test ---")
    product, _ = Product.objects.get_or_create(
        product_code='FIFO-VIS',
        defaults={'product_name': 'Visual Test Widget'}
    )
    
    if not hasattr(product, 'accounts'):
        ProductAccount.objects.create(
            product=product, sales_account_id=1, cogs_account_id=2,
            inventory_account_id=3, purchase_account_id=4,
            sales_return_account_id=5, inventory_adjustment_account_id=6
        )
        
    warehouse, _ = Warehouse.objects.get_or_create(warehouse_name='Visual test Depot', location='NY')

    # Clear old stock for clear testing
    WarehouseStock.objects.filter(product=product).delete()
    ProductLot.objects.filter(product=product).delete()
    InventoryTransaction.objects.filter(product=product).delete()
    
    return product, warehouse

async def run_visual_test(product, warehouse):
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            slow_mo=1000,
            args=['--start-maximized']
        )
        context = await browser.new_context(no_viewport=True)
        page = await context.new_page()

        # 1. Login
        await show_step(page, "1/6 - Login to Django Admin")
        await page.goto(f"{BASE_URL}/admin/login/")
        await page.fill('#id_username', USERNAME)
        await page.fill('#id_password', PASSWORD)
        await page.click('button[type="submit"]')
        await page.wait_for_url(f"{BASE_URL}/admin/**")

        # 2. Simulate 2 Purchases via Services
        await show_step(page, "2/6 - Simulating 2 backend Purchases (Lots @ $120 and $140)")
        
        # We need to wrap synchronous Django calls in `sync_to_async`
        from asgiref.sync import sync_to_async
        
        @sync_to_async
        def process_purc():
            InventoryAccountingService.process_purchase(
                product_id=product.id, warehouse_id=warehouse.id, qty=50, unit_cost=Decimal('120'),
                mfg_date=date(2026, 1, 1), ref_id=1001, accounts_payable_id=10
            )
            InventoryAccountingService.process_purchase(
                product_id=product.id, warehouse_id=warehouse.id, qty=50, unit_cost=Decimal('140'),
                mfg_date=date(2026, 2, 1), ref_id=1002, accounts_payable_id=10
            )
        await process_purc()
        
        # 3. View Stock
        await show_step(page, "3/6 - Viewing Warehouse Stock (Should be 100)")
        await page.goto(f"{BASE_URL}/admin/inventory_fifo/warehousestock/")
        await page.wait_for_timeout(3000)
        
        # 4. Process Sale
        await show_step(page, "4/6 - Simulating Sale of 60 Units (Triggers FIFO COGS)")
        @sync_to_async
        def process_s():
            InventoryAccountingService.process_sale(
                product_id=product.id, warehouse_id=warehouse.id, qty_sold=60, sale_price=Decimal('200'),
                ref_id=2001, accounts_receivable_id=11
            )
        await process_s()
        
        # 5. View Stock Again
        await show_step(page, "5/6 - Viewing Stock Again (Should be exactly 40 left)")
        await page.goto(f"{BASE_URL}/admin/inventory_fifo/warehousestock/")
        await page.wait_for_timeout(3000)
        
        # 6. View Transactions
        await show_step(page, "6/6 - Viewing Ledger. Note two sale records splitting the 60 units!")
        await page.goto(f"{BASE_URL}/admin/inventory_fifo/inventorytransaction/")
        # filter by product to see it clearly
        await page.wait_for_timeout(3000)
        
        # 7. View Journal
        await show_step(page, "View COGS Journal Entry")
        await page.goto(f"{BASE_URL}/admin/inventory_fifo/journalentry/")
        await page.wait_for_timeout(5000)
        
        print("Visual test complete.")
        await browser.close()

if __name__ == '__main__':
    product, warehouse = setup_test_data()
    asyncio.run(run_visual_test(product, warehouse))
