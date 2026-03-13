import os
import time
from playwright.sync_api import sync_playwright

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_viewport_size({"width": 1920, "height": 1080})
        
        # login
        page.goto('http://127.0.0.1:8585/admin/login/')
        page.fill('input[name="username"]', 'bot_test')
        page.fill('input[name="password"]', 'admin123')
        page.locator('input[type="submit"]').click()
        page.wait_for_load_state("networkidle")
        
        # INV
        page.goto('http://127.0.0.1:8585/admin/sales/invoice/add/')
        page.wait_for_load_state("networkidle")
        time.sleep(2)
        page.screenshot(path="invoice_cmp.png", full_page=True)
        
        # PO
        page.goto('http://127.0.0.1:8585/admin/purchase/purchaseorder/add/')
        page.wait_for_load_state("networkidle")
        time.sleep(2)
        page.screenshot(path="po_cmp.png", full_page=True)
        
        # PR
        page.goto('http://127.0.0.1:8585/admin/purchase/purchaserequest/add/')
        page.wait_for_load_state("networkidle")
        time.sleep(2)
        page.screenshot(path="pr_cmp.png", full_page=True)

        browser.close()

if __name__ == '__main__':
    run()
