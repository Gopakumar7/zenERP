import os
import django
from decimal import Decimal
from datetime import date

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from inventory_fifo.models import Product, ProductAccount, Warehouse, WarehouseStock, InventoryTransaction, ProductLot
from inventory_fifo.services import InventoryAccountingService

def test_fifo():
    print("--- Setting up Master Data ---")
    product, _ = Product.objects.get_or_create(
        product_code='WIDGET-01',
        defaults={'product_name': 'Super Widget'}
    )
    
    # Needs accounts
    if not hasattr(product, 'accounts'):
        ProductAccount.objects.create(
            product=product, sales_account_id=1, cogs_account_id=2,
            inventory_account_id=3, purchase_account_id=4,
            sales_return_account_id=5, inventory_adjustment_account_id=6
        )
        
    warehouse, _ = Warehouse.objects.get_or_create(warehouse_name='Main Depot', location='NY')

    # Clear old stock for clear testing
    WarehouseStock.objects.filter(product=product).delete()
    ProductLot.objects.filter(product=product).delete()
    InventoryTransaction.objects.filter(product=product).delete()

    print("--- Receiving Purchase 1 (50 units @ $120) ---")
    InventoryAccountingService.process_purchase(
        product_id=product.id, warehouse_id=warehouse.id, qty=50, unit_cost=Decimal('120'),
        mfg_date=date(2026, 1, 1), ref_id=1001, accounts_payable_id=10
    )

    print("--- Receiving Purchase 2 (50 units @ $140) ---")
    InventoryAccountingService.process_purchase(
        product_id=product.id, warehouse_id=warehouse.id, qty=50, unit_cost=Decimal('140'),
        mfg_date=date(2026, 2, 1), ref_id=1002, accounts_payable_id=10
    )
    
    total_stock = sum(s.quantity_on_hand for s in WarehouseStock.objects.filter(product=product))
    print(f"Total Stock: {total_stock} (Expected 100)")

    print("--- Executing Sale (60 units) ---")
    # Expected COGS: 50 * 120 + 10 * 140 = 6000 + 1400 = 7400
    cogs = InventoryAccountingService.process_sale(
        product_id=product.id, warehouse_id=warehouse.id, qty_sold=60, sale_price=Decimal('200'),
        ref_id=2001, accounts_receivable_id=11
    )
    
    print(f"Calculated COGS: {cogs} (Expected 7400.00)")
    
    remaining_stock = sum(s.quantity_on_hand for s in WarehouseStock.objects.filter(product=product))
    print(f"Remaining Stock: {remaining_stock} (Expected 40)")

    txns = InventoryTransaction.objects.filter(product=product, transaction_type='SALE')
    for txn in txns:
        print(f"Sale Txn -> Lot: {txn.lot.lot_number}, Qty: {txn.quantity}, Cost: {txn.unit_cost}")

if __name__ == '__main__':
    test_fifo()
