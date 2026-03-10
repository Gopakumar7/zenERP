from rest_framework import serializers
from .models import (
    Product, ProductPrice, ProductAccount, ProductLot,
    WarehouseStock, InventoryTransaction
)

class ProductPriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductPrice
        fields = ['id', 'price_type', 'currency', 'price', 'effective_from']

class ProductAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductAccount
        fields = [
            'id', 'sales_account_id', 'cogs_account_id', 'inventory_account_id',
            'purchase_account_id', 'sales_return_account_id', 'inventory_adjustment_account_id'
        ]

class ProductSerializer(serializers.ModelSerializer):
    prices = ProductPriceSerializer(many=True, required=False)
    accounts = ProductAccountSerializer(required=False)

    class Meta:
        model = Product
        fields = [
            'id', 'product_code', 'product_name', 'description', 'category_id',
            'brand', 'barcode', 'product_type', 'status', 'prices', 'accounts'
        ]

    def create(self, validated_data):
        prices_data = validated_data.pop('prices', [])
        accounts_data = validated_data.pop('accounts', None)
        product = Product.objects.create(**validated_data)
        
        for price_data in prices_data:
            ProductPrice.objects.create(product=product, **price_data)
            
        if accounts_data:
            ProductAccount.objects.create(product=product, **accounts_data)
            
        return product

class StockSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.product_name', read_only=True)
    lot_number = serializers.CharField(source='lot.lot_number', read_only=True)
    
    class Meta:
        model = WarehouseStock
        fields = [
            'id', 'warehouse_id', 'product_id', 'product_name',
            'lot_id', 'lot_number', 'quantity_on_hand', 'available_quantity'
        ]
