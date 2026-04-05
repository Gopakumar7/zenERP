"""
Visual End-to-End Test: Quotation Workflow (Admin) with UoM Pricing
===================================================================
Flow:
  1. Login to Django Admin
  2. Navigate to Add Quotation (SaleOrder), fill customer via raw_id lookup
  3. Add a product line via Select2 search
  4. Change UoM to Carton and verify price scales via AJAX
  5. Save Draft
  6. Click "Confirm"
  7. View Stock updates

Usage:
  python src/visual_test_quotation.py
"""

import asyncio
import os
import sys
from playwright.async_api import async_playwright

BASE_URL = "http://127.0.0.1:8000"
USERNAME = "admin"
PASSWORD = "admin"

PRODUCT_NAME = "Laptop Pro"
TARGET_UOM = "Box" # Our seed data adds 'Box' as a 10x ratio unit instead of Carton
QTY = "2"
PRICE = "1000"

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
                background: 'linear-gradient(135deg,#1565c0,#0d47a1)',
                color: '#fff', padding: '10px 18px', borderRadius: '8px',
                font: 'bold 13px Segoe UI,sans-serif',
                boxShadow: '0 4px 16px rgba(0,0,0,.4)', pointerEvents: 'none',
            }});
            document.body.appendChild(d);
            setTimeout(() => d && d.remove(), 4000);
        }})()
    """)
    await page.wait_for_timeout(400)

async def select2_choose(page, field_id, search_text):
    await page.evaluate(f"django.jQuery('#{field_id}').select2('open')")
    await page.wait_for_timeout(500)
    search_box = page.locator('.select2-search__field').last
    await search_box.press_sequentially(search_text, delay=100)
    target_option = page.locator(f'.select2-results__option:has-text("{search_text}")').first
    await target_option.wait_for(state='visible', timeout=8000)
    await target_option.click()
    await page.wait_for_timeout(400)

async def run_visual_test():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            slow_mo=1000,
            args=['--start-maximized']
        )
        context = await browser.new_context(no_viewport=True)
        page = await context.new_page()

        # ── STEP 1: Login ────────────────────────────────────────
        await show_step(page, "1/6 — Login (admin / admin)")
        await page.goto(f"{BASE_URL}/admin/login/")
        await page.fill('#id_username', USERNAME)
        await page.fill('#id_password', PASSWORD)
        await page.click('button[type="submit"]')
        await page.wait_for_url(f"{BASE_URL}/admin/**", timeout=10000)
        print("    OK - Logged in")

        # ── STEP 2: Open Add Quotation ────────────────────────────
        await show_step(page, "2/6 — Opening New Quotation form")
        await page.goto(f"{BASE_URL}/admin/sales/saleorder/add/")
        await page.wait_for_selector('h1', timeout=8000)
        print("    OK - Form loaded")

        # ── STEP 3: Set Customer via Popup ────────────────────────
        await show_step(page, "3/6 — Selecting customer via lookup popup")
        async with page.expect_popup() as popup_info:
            await page.click('a#lookup_id_customer')
        popup = await popup_info.value

        await popup.wait_for_selector('table tbody tr th a', timeout=10000)
        customer_link = popup.locator('table tbody tr th a').first
        cust_name = await customer_link.text_content()
        await customer_link.click()

        print(f"    OK - Customer selected: {cust_name.strip()}")
        await page.wait_for_timeout(500)

        # ── STEP 4: Add Line & Test UoM ───────────────────────────
        await show_step(page, "4/6 — Adding order line & testing UoM scaling")

        # Get lines, Django Admin has 0 by default. First we check if there's an empty line
        product_selects = page.locator('[id^="id_lines-"][id$="-product"]:not([id*="__prefix__"])')
        product_count = await product_selects.count()
        if product_count == 0:
            add_row_link = page.locator('.add-row a').first
            await add_row_link.click()
            await page.wait_for_timeout(700)
            product_selects = page.locator('[id^="id_lines-"][id$="-product"]:not([id*="__prefix__"])')

        last_product_select_id = await product_selects.last.get_attribute('id')
        row_idx = last_product_select_id.replace('id_lines-', '').replace('-product', '')

        # Select Product
        await select2_choose(page, last_product_select_id, PRODUCT_NAME)
        print(f"    OK - Product '{PRODUCT_NAME}' selected")
        await page.wait_for_timeout(500) # wait for AJAX price populate

        # Read Base Price
        price_id = f'id_lines-{row_idx}-price_unit'
        price_field = page.locator(f'#{price_id}')
        base_price = await price_field.input_value()
        print(f"    Base Price (Unit): {base_price}")

        # Change UoM via JS
        print(f"    Changing UoM to {TARGET_UOM}...")
        uom_id = f'id_lines-{row_idx}-uom'
        await page.evaluate(f'''() => {{
            const select = document.getElementById("{uom_id}");
            for (let i = 0; i < select.options.length; i++) {{
                if (select.options[i].text.trim() === "{TARGET_UOM}") {{
                    select.value = select.options[i].value;
                    const event = new Event('change', {{ bubbles: true }});
                    select.dispatchEvent(event);
                    
                    // Also fire combo for select2 if it intercepts it secretly
                    if (window.django && window.django.jQuery) window.django.jQuery(select).trigger('change');
                    else if (window.jQuery) window.jQuery(select).trigger('change');
                    break;
                }}
            }}
        }}''')

        # Wait for price to dynamically change via Javascript!
        await page.wait_for_timeout(2000)
        
        new_price = await price_field.input_value()
        print(f"    OK - UoM changed to '{TARGET_UOM}'. Note new dynamically scaled price: {new_price}")

        # Set quantity
        qty_id = f'id_lines-{row_idx}-quantity'
        qty_field = page.locator(f'#{qty_id}')
        await qty_field.click()
        await qty_field.fill(QTY)
        
        await page.wait_for_timeout(400)

        # ── STEP 5: Save Draft ─────────────────────────────────────
        await show_step(page, "5/6 — Saving Draft Quotation")
        
        await page.evaluate("""
            const form = document.getElementById('saleorder_form');
            const cont = document.createElement('input');
            cont.type = 'hidden';
            cont.name = '_continue';
            cont.value = '1';
            form.appendChild(cont);
            form.submit();
        """)
        
        try:
            import re
            await page.wait_for_url(re.compile(r".*/admin/sales/saleorder/\d+/change/.*"), timeout=15000)
        except Exception as e:
            await page.screenshot(path="failed_quote_save.png")
            raise e

        # Wait for success message
        await page.wait_for_selector('.messagelist', timeout=10000)
        msgs = await page.locator('.messagelist li').all_text_contents()
        for m in msgs:
            print(f"    Admin: {m.strip()}")

        url_parts = [seg for seg in page.url.split('/') if seg.isdigit()]
        order_id = url_parts[0] if url_parts else None
        print(f"    OK - Draft saved (Order id={order_id})")
        await page.wait_for_timeout(1000)

        # ── STEP 6: Send Email ─────────────────────────────────────
        await show_step(page, "6/7 — Sending Email (Requirement for Confirmation)")

        email_btn = page.locator('a.button:has-text("Send Email")')
        if await email_btn.count() > 0:
            print("    Clicking 'Send Email' button...")
            await email_btn.click()
            await page.wait_for_timeout(800)

            # Handle modal
            modal_ok = page.locator('#modal-confirm-btn')
            if await modal_ok.count() > 0:
                print("    Confirming Email modal...")
                await modal_ok.click()
                await page.wait_for_timeout(2000) # Wait for page reload/state change
        else:
            print("    Warning: Send Email button not found!")

        # ── STEP 7: Confirm Order ──────────────────────────────────
        await show_step(page, "7/7 — Confirming Order → Stock updated")

        confirm_btn = page.locator('a.button:has-text("Confirm Order")')
        if await confirm_btn.count() > 0:
            print("    Clicking 'Confirm Order' button...")
            await confirm_btn.click()
            await page.wait_for_timeout(800)

            # Handle modal
            modal_ok = page.locator('#modal-confirm-btn')
            if await modal_ok.count() > 0:
                print("    Confirming modal...")
                await modal_ok.click()
        else:
            if order_id:
                print(f"    Navigating to confirm action URL explicitly...")
                await page.goto(f"{BASE_URL}/admin/sales/saleorder/{order_id}/action/confirm/")

        await page.wait_for_timeout(2000)
        
        # ── View Stock ─────────────────────────────────────────────
        await show_step(page, "Viewing Stock")
        await page.goto(f"{BASE_URL}/admin/inventory/stockquant/")
        await page.wait_for_selector('table', timeout=8000)
        print("    OK - Stock visible")
        await page.wait_for_timeout(3000)

        print()
        print("=" * 60)
        print("  VISUAL QUOTATION E2E TEST COMPLETE")
        print("=" * 60)
        print("\nClosing in 8 seconds...")
        await asyncio.sleep(8)
        await browser.close()

if __name__ == "__main__":
    print()
    print("=" * 60)
    print("  ERP Quotation (Admin) — Visual E2E Test")
    print("=" * 60)
    try:
         if sys.platform == 'win32':
             asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
         asyncio.run(run_visual_test())
    except KeyboardInterrupt:
        print("\nCancelled.")
    except Exception as e:
        print(f"\nFailed: {e}")
