from rest_framework import serializers
from .models import Customer, Invoice, InvoiceLine
from inventory.models import Product, Uom, Batch
from accounts.models import Tax

class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ['id', 'name', 'customer_code', 'phone', 'email', 'tax_number', 'credit_limit', 'billing_same_as_shipping', 'address_line1', 'city', 'state', 'postal_code', 'country']

class UomSerializer(serializers.ModelSerializer):
    class Meta:
        model = Uom
        fields = ['id', 'name', 'ratio']

class BatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Batch
        fields = ['id', 'name', 'product', 'purchase_cost']

class ProductSerializer(serializers.ModelSerializer):
    uom_name = serializers.CharField(source='uom.name', read_only=True)
    class Meta:
        model = Product
        fields = ['id', 'name', 'type', 'standard_price', 'minimum_cost', 'uom', 'uom_name']

class TaxSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tax
        fields = ['id', 'name', 'amount', 'amount_type', 'price_include', 'type_tax_use']

class InvoiceLineSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False, allow_null=True)
    product_name = serializers.CharField(source='product.name', read_only=True)
    uom_name = serializers.CharField(source='uom.name', read_only=True)

    class Meta:
        model = InvoiceLine
        fields = [
            'id', 'product', 'product_name', 'description', 'quantity', 'uom', 'uom_name',
            'price_unit', 'discount', 'batch', 'batch_purchase_cost', 'latest_purchase_cost',
            'taxes', 'price_subtotal', 'price_tax', 'price_total'
        ]

class InvoiceSerializer(serializers.ModelSerializer):
    lines = InvoiceLineSerializer(many=True)
    customer_details = CustomerSerializer(source='customer', read_only=True)

    class Meta:
        model = Invoice
        fields = [
            'id', 'name', 'date_invoice', 'customer', 'customer_name', 'customer_phone',
            'customer_details', 'payment_method', 'payment_terms', 'date_due', 'type',
            'state', 'amount_total', 'customer_address', 'billing_address', 'lines',
            'zatca_uuid', 'zatca_hash', 'zatca_previous_hash', 'zatca_qr_code',
            'zatca_status', 'zatca_error_log', 'zatca_xml'
        ]

    def create(self, validated_data):
        lines_data = validated_data.pop('lines', [])
        taxes_data_list = []
        for line in lines_data:
            taxes_data_list.append(line.pop('taxes', []))
        
        invoice = Invoice.objects.create(**validated_data)
        
        for i, line_data in enumerate(lines_data):
            taxes = taxes_data_list[i]
            line = InvoiceLine.objects.create(invoice=invoice, **line_data)
            if taxes:
                line.taxes.set(taxes)
            line.compute_taxes()
            
        invoice.save() # Trigger totals recalculation
        return invoice

    def update(self, instance, validated_data):
        lines_data = validated_data.pop('lines', None)
        
        # Update Invoice fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        
        if lines_data is not None:
            # Handle lines: basic implementation deletes and recreates, or updates based on ID
            # For simplicity, we can delete existing and recreate or match by ID
            existing_lines = {line.id: line for line in instance.lines.all()}
            for line_data in lines_data:
                line_id = line_data.get('id')
                taxes = line_data.pop('taxes', [])
                if line_id and line_id in existing_lines:
                    # Update
                    line = existing_lines.pop(line_id)
                    for attr, value in line_data.items():
                        setattr(line, attr, value)
                    line.save()
                    if taxes is not None:
                        line.taxes.set(taxes)
                    line.compute_taxes()
                else:
                    # Create
                    line = InvoiceLine.objects.create(invoice=instance, **line_data)
                    if taxes:
                        line.taxes.set(taxes)
                    line.compute_taxes()
                    
            # Delete remaining
            for line in existing_lines.values():
                line.delete()
                
            instance.save() # Recalculate totals
            
        return instance
