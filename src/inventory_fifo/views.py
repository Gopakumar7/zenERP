from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.decorators import action
from .models import Product, WarehouseStock, Warehouse
from .serializers import ProductSerializer, StockSerializer 
from .services import InventoryAccountingService
from django.utils.dateparse import parse_date

class ProductViewSet(viewsets.ModelViewSet):
    """CRUD API for Product Master. Expects nested attributes for accounts & prices."""
    queryset = Product.objects.all()
    serializer_class = ProductSerializer

class InventoryViewSet(viewsets.ViewSet):
    """READ endpoints for Warehouse Inventory."""
    
    def list(self, request):
        stocks = WarehouseStock.objects.filter(quantity_on_hand__gt=0)
        return Response(StockSerializer(stocks, many=True).data)

class TransactionViewSet(viewsets.ViewSet):
    """Endpoints triggering core flows."""
    
    @action(detail=False, methods=['post'])
    def purchase(self, request):
        data = request.data
        try:
            InventoryAccountingService.process_purchase(
                product_id=data['product_id'],
                warehouse_id=data['warehouse_id'],
                qty=data['quantity'],
                unit_cost=data['unit_cost'],
                mfg_date=parse_date(data['manufacture_date']),
                ref_id=data['reference_id'],
                accounts_payable_id=data['accounts_payable_id']
            )
            return Response({"status": "Purchase logged and accounting created"}, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def sell(self, request):
        data = request.data
        try:
            InventoryAccountingService.process_sale(
                product_id=data['product_id'],
                warehouse_id=data['warehouse_id'],
                qty_sold=data['quantity'],
                sale_price=data['sale_price'],
                ref_id=data['reference_id'],
                accounts_receivable_id=data['accounts_receivable_id']
            )
            return Response({"status": "Sale processed. FIFO allocated. COGS and Revenue created."}, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
