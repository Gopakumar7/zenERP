"""
Visual End-to-End Test: Invoice Workflow
========================================
Flow:
  1. Login to Django Admin
  2. Navigate to Add Invoice, fill customer via raw_id lookup click
  3. Add a product line via Select2 search
  4. Save Draft
  5. Click "Confirm" (triggers Stock deduct + Journal Entry)
  6. View Stock (negative allowed)
  7. View Journal Entries (accounts)

Usage:
  python src/manage.py runserver           # terminal 1
  python src/visual_test_invoice.py        # terminal 2
"""

import asyncio
import os
import sys
from playwright.async_api import async_playwright

BASE_URL = "http://127.0.0.1:8000"
USERNAME = "admin"
PASSWORD = "admin"
PRODUCT_NAME = "Laptop Pro"
QTY = "2"
PRICE = "1200"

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
            slow_mo=2000,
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

        # ── STEP 2: Open Add Invoice ──────────────────────────────
        await show_step(page, "2/6 — Opening New Invoice form")
        await page.goto(f"{BASE_URL}/admin/sales/invoice/add/")
        await page.wait_for_selector('h1', timeout=8000)
        print("    OK - Form loaded")

        # ── STEP 3: Set Customer via Popup Window ─────────────────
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

        # ── STEP 4: Add Invoice Line ───────────────────────────────
        await show_step(page, "4/6 — Adding invoice line (product + qty + price)")

        # Django inline has an empty extra row by default, usually index 0
        row_index = 0

        await page.wait_for_timeout(500)
        
        # 1. Product (Autocomplete)
        print(f"    Product field: #id_lines-{row_index}-product")
        # Get all product selects and pick the LAST one (newly added row)
        product_selects = page.locator('[id^="id_lines-"][id$="-product"]:not([id*="__prefix__"])')
        count = await product_selects.count()
        if count == 0:
            raise Exception("No product select found after clicking 'Add another'")

        last_product_select_id = await product_selects.last.get_attribute('id')
        print(f"    Product field: #{last_product_select_id}")

        # Use Select2 to search and choose the product
        await select2_choose(page, last_product_select_id, PRODUCT_NAME)
        print(f"    OK - Product '{PRODUCT_NAME}' selected")

        # Set quantity
        row_idx = last_product_select_id.replace('id_lines-', '').replace('-product', '')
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
        await show_step(page, "5/6 — Saving Draft Invoice")
        
        # Inject _continue and submit form directly to bypass HTML5 blocks
        await page.evaluate("""
            const form = document.getElementById('invoice_form');
            const cont = document.createElement('input');
            cont.type = 'hidden';
            cont.name = '_continue';
            cont.value = '1';
            form.appendChild(cont);
            form.submit();
        """)
        
        try:
            import re
            await page.wait_for_url(re.compile(r".*/admin/sales/invoice/\d+/change/.*"), timeout=15000)
        except Exception as e:
            invalid_fields = await page.evaluate("""
                Array.from(document.querySelectorAll(':invalid'))
                     .map(el => el.name || el.id || el.className || el.tagName)
                     .filter(n => n !== 'FORM')
            """)
            print(f"    [DEBUG] HTML5 Invalid Fields: {invalid_fields}")
            
            # Take a screenshot to see what's wrong visually
            await page.screenshot(path="failed_save.png")
            print("    [DEBUG] Saved screenshot to failed_save.png")
            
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

        invoice_url = page.url
        parts = [seg for seg in invoice_url.split('/') if seg.isdigit()]
        invoice_id = parts[0] if parts else None
        print(f"    OK - Draft saved (Invoice id={invoice_id})")
        await page.wait_for_timeout(1000)

        # ── STEP 6: Click "Confirm" ────────────────────────────────
        await show_step(page, "6/6 - Confirming Invoice -> Stock & Accounts updated")

        confirm_btn = page.locator('a.button:has-text("Confirm")')
        if await confirm_btn.count() > 0:
            print("    Clicking 'Confirm' button...")
            await confirm_btn.click()
            await page.wait_for_timeout(800)

            # Handle modal OK
            modal_ok = page.locator('#modal-confirm-btn')
            if await modal_ok.count() > 0:
                print("    Confirming modal...")
                await modal_ok.click()
        elif invoice_id:
            print(f"    'Confirm' not found, navigating to action URL...")
            await page.goto(f"{BASE_URL}/admin/sales/invoice/{invoice_id}/action/confirm/")
        else:
            print("    WARNING: Could not confirm the invoice")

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
        await show_step(page, "Viewing Stock (negative = allowed, shown in orange)")
        await page.goto(f"{BASE_URL}/admin/inventory/stockquant/")
        await page.wait_for_selector('table', timeout=8000)
        # Highlight any negative stock rows in orange
        await page.evaluate("""
            document.querySelectorAll('table tbody tr').forEach(row => {
                row.querySelectorAll('td').forEach(cell => {
                    const v = parseInt(cell.textContent.trim());
                    if (!isNaN(v) && v < 0) {
                        row.style.background = '#fff3cd';
                        cell.style.color = '#e65100';
                        cell.style.fontWeight = 'bold';
                        cell.title = 'Negative stock (allowed)';
                    }
                });
            });
        """)
        print("    OK - Stock quants visible")
        await page.wait_for_timeout(3000)

        # ── BONUS: View Journal Entries ────────────────────────────
        await show_step(page, "Viewing Journal Entries (Accounts)")
        await page.goto(f"{BASE_URL}/admin/accounts/journalentry/?o=-1")
        await page.wait_for_selector('table', timeout=8000)
        print("    OK - Journal Entries visible")
        await page.wait_for_timeout(3500)

        print()
        print("=" * 55)
        print("  VISUAL END-TO-END TEST COMPLETE")
        print("=" * 55)
        print("\nClosing in 8 seconds...")
        await asyncio.sleep(8)
        await browser.close()

if __name__ == "__main__":
    print()
    print("=" * 55)
    print("  ERP Invoice — Visual E2E Test")
    print("=" * 55)
    print(f"\n  Server : {BASE_URL}")
    print(f"  Login  : {USERNAME} / {PASSWORD}")
    print()
    try:
        asyncio.run(run_visual_test())
    except KeyboardInterrupt:
        print("\nCancelled.")
    except Exception as e:
        print(f"\nFailed: {e}")
