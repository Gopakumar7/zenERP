from django.db import transaction
from django.utils import timezone
from decimal import Decimal
from .models import (
    Product, ProductLot, WarehouseStock, InventoryTransaction,
    JournalEntry, JournalLine
)

class InventoryAccountingService:
    
    @staticmethod
    def _create_journal(date, ref_type, ref_id, desc, lines):
        """Helper to create balanced journal entries."""
        entry = JournalEntry.objects.create(
            journal_date=date,
            reference_type=ref_type,
            reference_id=ref_id,
            description=desc
        )
        for act_id, dr, cr in lines:
            if dr > 0 or cr > 0:
                JournalLine.objects.create(
                    journal=entry,
                    account_id=act_id,
                    debit=dr,
                    credit=cr
                )
        return entry

    @staticmethod
    @transaction.atomic
    def process_purchase(product_id, warehouse_id, qty, unit_cost, mfg_date, ref_id, accounts_payable_id):
        """Processes goods received, creates lot, stock, and generates journals."""
        
        product = Product.objects.get(id=product_id)
        
        # 1. Create Lot
        lot_number = f"LOT-{product.id}-{timezone.now().timestamp()}"
        lot = ProductLot.objects.create(
            product=product,
            lot_number=lot_number,
            purchase_cost=unit_cost,
            manufacture_date=mfg_date
        )

        # 2. Add Stock
        stock, _ = WarehouseStock.objects.get_or_create(
            warehouse_id=warehouse_id, product=product, lot=lot
        )
        stock.quantity_on_hand += qty
        stock.save()

        # 3. Create Transaction Ledger
        InventoryTransaction.objects.create(
            product=product, lot=lot, warehouse_id=warehouse_id,
            transaction_type='PURCHASE', quantity=qty,
            unit_cost=unit_cost, reference_type='purchase_order',
            reference_id=ref_id
        )

        # 4. Create Accounting Journals
        # Dr. Inventory Asset | Cr. Accounts Payable
        total_cost = unit_cost * qty
        accts = product.accounts
        InventoryAccountingService._create_journal(
            date=timezone.now().date(),
            ref_type='purchase_order', ref_id=ref_id,
            desc=f"Purchase of {qty} {product.product_name}",
            lines=[
                (accts.inventory_account_id, total_cost, 0), # Debit Inventory
                (accounts_payable_id, 0, total_cost)         # Credit Payable
            ]
        )
        return lot

    @staticmethod
    @transaction.atomic
    def process_sale(product_id, warehouse_id, qty_sold, sale_price, ref_id, accounts_receivable_id):
        """Validates FIFO, deducts stock, and generates Revenue and COGS journals."""
        
        product = Product.objects.get(id=product_id)
        
        if product.product_type == 'service':
            return # Skip inventory tracking for services
            
        remaining_qty = qty_sold
        total_cogs = Decimal('0.00')

        # 1. Retrieve lots via FIFO (Oldest first)
        available_lots = WarehouseStock.objects.filter(
            product=product, warehouse_id=warehouse_id, quantity_on_hand__gt=0
        ).order_by('lot__manufacture_date')

        for stock in available_lots:
            if remaining_qty <= 0:
                break
                
            qty_available = stock.available_quantity
            qty_to_deduct = min(remaining_qty, qty_available)
            
            if qty_to_deduct <= 0:
                continue

            # Accumulate COGS
            cost = stock.lot.purchase_cost
            total_cogs += cost * Decimal(qty_to_deduct)
            
            # Deduct Stock
            stock.quantity_on_hand -= qty_to_deduct
            stock.save()

            # Record Inventory Transaction for this lot chunk
            InventoryTransaction.objects.create(
                product=product, lot=stock.lot, warehouse_id=warehouse_id,
                transaction_type='SALE', quantity=-qty_to_deduct,
                unit_cost=cost, reference_type='sales_order',
                reference_id=ref_id
            )
            
            remaining_qty -= qty_to_deduct

        if remaining_qty > 0:
            raise ValueError(f"Insufficient stock for {product.product_name}. Short by {remaining_qty}.")

        # 3. Automatic Accounting Entries
        # REVENUE JOURNAL: Dr. AR | Cr. Revenue
        total_revenue = Decimal(sale_price) * Decimal(qty_sold)
        accts = product.accounts
        
        InventoryAccountingService._create_journal(
            date=timezone.now().date(),
            ref_type='sales_order', ref_id=ref_id,
            desc=f"Sale of {qty_sold} {product.product_name}",
            lines=[
                (accounts_receivable_id, total_revenue, 0), # Dr AR
                (accts.sales_account_id, 0, total_revenue)  # Cr Sales
            ]
        )

        # COST JOURNAL (COGS): Dr. COGS | Cr. Inventory 
        InventoryAccountingService._create_journal(
            date=timezone.now().date(),
            ref_type='sales_order', ref_id=ref_id,
            desc=f"COGS for Sale of {qty_sold} {product.product_name}",
            lines=[
                (accts.cogs_account_id, total_cogs, 0),      # Dr COGS
                (accts.inventory_account_id, 0, total_cogs)  # Cr Inventory
            ]
        )
        return total_cogs
