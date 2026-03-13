import os
import time
from playwright.sync_api import sync_playwright

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        
        errors = []
        page.on('console', lambda msg: errors.append(msg.text) if msg.type in ['error', 'warning'] else None)
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        
        # login
        page.goto('http://127.0.0.1:8585/admin/login/')
        page.fill('input[name="username"]', 'bot_test')
        page.fill('input[name="password"]', 'admin123')
        btn = page.locator('input[type="submit"], button[type="submit"]').first
        if btn.count() > 0: btn.click()
        page.wait_for_load_state("networkidle")
        
        # go to purchase order add
        page.goto('http://127.0.0.1:8585/admin/purchase/purchaseorder/add/')
        page.wait_for_load_state("networkidle")
        
        # use jQuery
        res = page.evaluate('''() => {
            if (typeof django !== "undefined" && django.jQuery) {
                return django.jQuery("#lines-group .tabular.inline-related tbody:first > tr.form-row").length;
            }
            return -1;
        }''')
        print("Initial form rows found by jQuery selector:", res)
        
        # click add row
        add_btn = page.locator('.add-row a').first
        if add_btn.count() > 0:
            print("Found add button, clicking...")
            add_btn.click()
            time.sleep(1)
            
            # verify id
            sel = page.locator('select[id*="product"]').all()
            ids = [s.get_attribute('id') for s in sel]
            print("Select IDs after click:", ids)
        else:
            print("Add button not found.")
            
        print("Console errors gathered:")
        for err in errors:
            print("ERROR/WARN:", err)

        browser.close()

if __name__ == '__main__':
    run()
