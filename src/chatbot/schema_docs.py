"""
This file contains the "Business Logic" and "Schema Description" 
specifically optimized for a Small Language Model (SLM) like Phi-3.
"""

SYSTEM_CAPABILITIES = """
**MindZen ERP System Capabilities:**

1.  **Sales Management**: 
    - Create Quotations (`sales_saleorder` status='draft')
    - Confirm Sales Orders (status='sale')
    - Generate Invoices (`sales_invoice`) from Orders.
    - Track Customer details (`sales_customer`).

2.  **Purchase Management**:
    - Create RFQs (`purchase_purchaseorder` status='draft')
    - Confirm Purchase Orders (status='purchase')
    - Receive Goods via GRN (`purchase_goodsreceipt`).
    - Manage Vendor Bills (`purchase_vendorbill`).

3.  **Inventory Management**:
    - Track Product Stock (`inventory_stockquant`).
    - Manage Operations/Moves (`inventory_stockmove`).
    - Define Products (`inventory_product`) and Categories.
    - Warehouses & Locations (`inventory_stocklocation`).

4.  **Accounting**:
    - Track Journal Entries (`accounts_journalentry`) and Items.
    - Chart of Accounts (`accounts_account`).
    - Manage Taxes (`accounts_tax`).

5.  **Van Sales**:
    - Manage Mobile Sales Routes.
    - Track Van Stock and Sessions (`van_sales_vansession`).
"""

# Dictionary mapping Table Name -> Context for LLM
# Keys MUST match actual DB table names (e.g. app_model)
SCHEMA_DOCS = {
    # --- SALES ---
    'sales_saleorder': {
        'desc': "Sales Orders and Quotations. Links to Customer.",
        'cols': "id, name (SO/001), state (draft, sale, done, cancel), date_order, amount_total, customer_id (FK), user_id (Salesperson)",
        'tips': "Filter by state='sale' for confirmed orders. Join `sales_customer` using customer_id."
    },
    'sales_saleorderline': {
        'desc': "Items within a Sales Order.",
        'cols': "id, order_id (FK), product_id (FK), quantity, price_unit, subtotal",
        'tips': "Join `inventory_product` on product_id to get names."
    },
    'sales_customer': {
        'desc': "Customers and contacts. Stores addresses and credit limits.",
        'cols': "id, name, email, phone, city, credit_limit",
        'tips': "Use `name LIKE '%Query%'` for searching."
    },
    'sales_invoice': {
        'desc': "Customer Invoices and Credit Notes.",
        'cols': "id, name (INV/001), state (draft, posted, paid), amount_total, date_invoice, customer_id",
        'tips': "state='posted' means valid debt. state='paid' means settled."
    },

    # --- PURCHASE ---
    'purchase_purchaseorder': {
        'desc': "Purchase Orders (PO) and RFQs to Vendors.",
        'cols': "id, name (PO/001), state (draft, purchase, done), amount_total, vendor_id (FK), date_order",
        'tips': "Join `purchase_vendor` on vendor_id."
    },
    'purchase_vendor': {
        'desc': "Suppliers and Service Providers.",
        'cols': "id, name, email, phone, city",
        'tips': ""
    },
    
    # --- INVENTORY ---
    'inventory_product': {
        'desc': "Products, Services, and Consumables master data.",
        'cols': "id, name, type (product/service), list_price (Sale Price), standard_price (Cost), uom_id",
        'tips': "Important: 'product' type determines stock tracking."
    },
    'inventory_stockquant': {
        'desc': "Current Stock Levels (On Hand).",
        'cols': "id, product_id, location_id, quantity",
        'tips': "Sum quantity group by product_id to get Total Stock. Filter location_id for specific warehouses."
    },
    'inventory_stocklocation': {
        'desc': "Physical or Virtual locations (Warehouse, Shelf, Vendor, Customer).",
        'cols': "id, name, usage (internal, customer, supplier, inventory)",
        'tips': "usage='internal' represents our physical stock."
    },

    # --- ACCOUNTS ---
    'accounts_account': {
        'desc': "General Ledger Accounts (Chart of Accounts).",
        'cols': "id, code, name, type (receivable, payable, bank, cash, income, expense)",
        'tips': ""
    },
    'accounts_journalentry': {
        'desc': "Accounting Moves / Journal Entries.",
        'cols': "id, name, date, ref, state (draft, posted), journal_id",
        'tips': "Master table for all financial transactions."
    },
}
