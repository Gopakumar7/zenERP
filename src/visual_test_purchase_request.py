"""
Visual End-to-End Test: Purchase Request Workflow
=================================================
Flow:
  1. Login to Django Admin
  2. Navigate to Add Purchase Request, fill vendor via raw_id lookup click
  3. Add a product line via Select2 search
  4. Save Draft
  5. Click "Confirm & Post" (triggers Stock receipt + Journal Entry)
  6. View Stock (incoming GRN stock)
  7. View Journal Entries (accounts payable)

Usage:
  python src/manage.py runserver                  # terminal 1
  python src/visual_test_purchase_request.py      # terminal 2
"""

import asyncio
import os
import sys
from playwright.async_api import async_playwright

BASE_URL = "http://127.0.0.1:8000"
USERNAME = "admin"
PASSWORD = "admin"
PRODUCT_NAME = "Laptop Pro"
QTY = "4"
PRICE = "850"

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
    """Type into a Select2 autocomplete field and choose the matching result."""
    # Open the Select2 dropdown using Django's bundled jQuery
    await page.evaluate(f"django.jQuery('#{field_id}').select2('open')")
    await page.wait_for_timeout(500)

    # Type into the search box that appears (simulating real typing to trigger AJAX)
    search_box = page.locator('.select2-search__field').last
    await search_box.press_sequentially(search_text, delay=100)
    
    # Wait for the specific option containing our text to appear (ignores "Searching...")
    target_option = page.locator(f'.select2-results__option:has-text("{search_text}")').first
    await target_option.wait_for(state='visible', timeout=8000)
    await target_option.click()
    
    await page.wait_for_timeout(400)

async def run_visual_test():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            slow_mo=1000, # Moderately slow for presentation
            args=['--start-maximized']
        )
        context = await browser.new_context(no_viewport=True)
        page = await context.new_page()

        # ── STEP 1: Login ────────────────────────────────────────
        await show_step(page, "1/7 — Login (admin / admin)")
        await page.goto(f"{BASE_URL}/admin/login/")
        await page.fill('#id_username', USERNAME)
        await page.fill('#id_password', PASSWORD)
        await page.click('button[type="submit"]')
        await page.wait_for_url(f"{BASE_URL}/admin/**", timeout=10000)
        print("    OK - Logged in")

        # ── STEP 2: Open Add Purchase Request ─────────────────────
        await show_step(page, "2/6 — Opening New Purchase Request form")
        await page.goto(f"{BASE_URL}/admin/purchase/purchaserequest/add/")
        await page.wait_for_selector('h1', timeout=8000)
        print("    OK - Form loaded")

        # ── STEP 3: Set Vendor via Autocomplete ───────────────────
        await show_step(page, "3/6 — Selecting vendor via Autocomplete")
        
        vendor_select_id = "id_vendor"
        print(f"    Vendor field: #{vendor_select_id}")
        
        await select2_choose(page, vendor_select_id, "Global Supplies")
        print("    OK - Vendor 'Global Supplies' selected")
        await page.wait_for_timeout(500)

        # ── STEP 4: Add Purchase Line ──────────────────────────────
        await show_step(page, "4/6 — Adding request line (product + qty + price)")

        # Click "Add another Purchase Request Line" to create a new row
        add_row_link = page.locator('.add-row a').first
        await add_row_link.click()
        await page.wait_for_timeout(700)

        # Get all product selects and pick the LAST one (newly added row)
        product_selects = page.locator('[id^="id_lines-"][id$="-product"]:not([id*="__prefix__"])')
        count = await product_selects.count()
        if count == 0:
            raise Exception("No product select found after clicking 'Add another'")

        product_select_id = await product_selects.last.get_attribute('id')
        print(f"    Product field: #{product_select_id}")

        # Use Select2 to search and choose the product
        await select2_choose(page, product_select_id, PRODUCT_NAME)
        print(f"    OK - Product '{PRODUCT_NAME}' selected")

        # Set quantity
        row_idx = product_select_id.replace('id_lines-', '').replace('-product', '')
        qty_id = f'id_lines-{row_idx}-quantity'
        qty_field = page.locator(f'#{qty_id}')
        await qty_field.click()
        await qty_field.fill(QTY)

        # Set price
        price_id = f'id_lines-{row_idx}-price_unit'
        price_field = page.locator(f'#{price_id}')
        await price_field.click()
        await price_field.fill(PRICE)

        print(f"    OK - {PRODUCT_NAME} x{QTY} @ {PRICE}")
        await page.wait_for_timeout(400)

        # ── STEP 5: Save Draft ─────────────────────────────────────
        await show_step(page, "5/6 — Saving Draft Purchase Request")
        
        # Inject _continue and submit form directly to bypass HTML5 blocks
        await page.evaluate("""
            const form = document.getElementById('purchaserequest_form');
            const cont = document.createElement('input');
            cont.type = 'hidden';
            cont.name = '_continue';
            cont.value = '1';
            form.appendChild(cont);
            form.submit();
        """)
        
        try:
            import re
            await page.wait_for_url(re.compile(r".*/admin/purchase/purchaserequest/\d+/change/.*"), timeout=15000)
        except Exception as e:
            invalid_fields = await page.evaluate("""
                Array.from(document.querySelectorAll(':invalid'))
                     .map(el => el.name || el.id || el.className || el.tagName)
                     .filter(n => n !== 'FORM')
            """)
            print(f"    [DEBUG] HTML5 Invalid Fields: {invalid_fields}")
            await page.screenshot(path="failed_purchase_save.png")
            print("    [DEBUG] Saved screenshot to failed_purchase_save.png")
            
            errors = await page.locator('.errornote, .errorlist').all_text_contents()
            if errors:
                print(f"    Failed to save due to form errors: {errors}")
            else:
                print(f"    Failed to save, unknown reason. Current URL: {page.url}")
            raise e

        # Wait for the success message explicitly to be sure page is ready
        await page.wait_for_selector('.messagelist', timeout=10000)

        msgs = await page.locator('.messagelist li').all_text_contents()
        for m in msgs:
            print(f"    Admin: {m.strip()}")

        request_url = page.url
        parts = [seg for seg in request_url.split('/') if seg.isdigit()]
        request_id = parts[0] if parts else None
        print(f"    OK - Draft saved (Request id={request_id})")
        await page.wait_for_timeout(1000)

        # ── STEP 6: Click "Confirm & Post" ─────────────────────────
        await show_step(page, "6/6 — Confirming Request → Stock & Accounts updated")

        confirm_btn = page.locator('a.button:has-text("Confirm & Post")')
        if await confirm_btn.count() > 0:
            print("    Clicking 'Confirm & Post' button...")
            await confirm_btn.click()
            await page.wait_for_timeout(800)

            # Handle modal OK (from erpModal custom dialog)
            modal_ok = page.locator('#modal-confirm-btn')
            if await modal_ok.count() > 0:
                print("    Confirming modal...")
                await modal_ok.click()
        elif request_id:
            print(f"    'Confirm & Post' not found, navigating to action URL...")
            await page.goto(f"{BASE_URL}/admin/purchase/purchaserequest/{request_id}/action/confirm/")
        else:
            print("    WARNING: Could not confirm the request")

        await page.wait_for_timeout(2000)
        try:
            await page.wait_for_selector('.messagelist', timeout=5000)
            msgs = await page.locator('.messagelist li').all_text_contents()
            for m in msgs:
                prefix = "ERROR" if "error" in m.lower() else "OK"
                print(f"    [{prefix}] {m.strip()}")
        except Exception:
            pass

        # ── BONUS: View Stock ──────────────────────────────────────
        await show_step(page, "Viewing Stock (Incoming GRN shown in green)")
        await page.goto(f"{BASE_URL}/admin/inventory/stockquant/")
        await page.wait_for_selector('table', timeout=8000)
        # Highlight any rows with the product we just bought
        await page.evaluate(f"""
            document.querySelectorAll('table tbody tr').forEach(row => {{
                if (row.textContent.includes('{PRODUCT_NAME}')) {{
                    row.style.background = '#d4edda';
                    row.style.color = '#155724';
                    row.style.fontWeight = 'bold';
                }}
            }});
        """)
        print("    OK - Stock quants visible")
        await page.wait_for_timeout(3000)

        # ── BONUS: View Journal Entries ────────────────────────────
        await show_step(page, "Viewing Journal Entries (Accounts Payable)")
        await page.goto(f"{BASE_URL}/admin/accounts/journalentry/?o=-1")
        await page.wait_for_selector('table', timeout=8000)
        print("    OK - Journal Entries visible")
        await page.wait_for_timeout(3500)

        print()
        print("=" * 60)
        print("  VISUAL PURCHASE REQUEST E2E TEST COMPLETE")
        print("=" * 60)
        print("\nClosing in 8 seconds...")
        await asyncio.sleep(8)
        await browser.close()

if __name__ == "__main__":
    print()
    print("=" * 60)
    print("  ERP Purchase Request — Visual E2E Test")
    print("=" * 60)
    print(f"\n  Server : {BASE_URL}")
    print(f"  Login  : {USERNAME} / {PASSWORD}")
    print()
    try:
         # Set proactor event loop for Windows compatibility if needed
         if sys.platform == 'win32':
             asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
         asyncio.run(run_visual_test())
    except KeyboardInterrupt:
        print("\nCancelled.")
    except Exception as e:
        print(f"\nFailed: {e}")
