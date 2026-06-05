from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import Customer, Invoice
from inventory.models import Product, Uom, Batch
from accounts.models import Tax
from .serializers import (
    CustomerSerializer, InvoiceSerializer, ProductSerializer, TaxSerializer,
    UomSerializer, BatchSerializer
)

class CustomerViewSet(viewsets.ModelViewSet):
    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    search_fields = ['name', 'customer_code', 'phone', 'email']

class UomViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Uom.objects.all()
    serializer_class = UomSerializer
    search_fields = ['name']

class BatchViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Batch.objects.all()
    serializer_class = BatchSerializer
    search_fields = ['name']
    filterset_fields = ['product']

    def get_queryset(self):
        queryset = super().get_queryset()
        product_id = self.request.query_params.get('product', None)
        if product_id is not None:
            queryset = queryset.filter(product_id=product_id)
        return queryset

class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    search_fields = ['name']

class TaxViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TaxSerializer

    def get_queryset(self):
        from core.models import CompanyConfiguration
        from django.db.models import Q
        config = CompanyConfiguration.get_solo()
        queryset = Tax.objects.filter(type_tax_use='sale')
        if config and config.tax_name:
            queryset = queryset.filter(Q(tax_scope=config.tax_name) | Q(tax_scope__isnull=True) | Q(tax_scope=''))
        return queryset


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def company_config_view(request):
    """Returns company-level config for the React UI, including the default sale tax."""
    from core.models import CompanyConfiguration
    config = CompanyConfiguration.get_solo()
    default_tax_id = config.default_sale_tax_id if config else None
    default_tax_name = None
    default_tax_amount = None
    default_tax_amount_type = None
    if default_tax_id:
        try:
            tax = Tax.objects.get(pk=default_tax_id)
            default_tax_name = tax.name
            default_tax_amount = float(tax.amount)
            default_tax_amount_type = tax.amount_type
        except Tax.DoesNotExist:
            default_tax_id = None
    return Response({
        'default_sale_tax_id': default_tax_id,
        'default_sale_tax_name': default_tax_name,
        'default_sale_tax_amount': default_tax_amount,
        'default_sale_tax_amount_type': default_tax_amount_type,
        'currency_symbol': config.currency_symbol if config else '$',
    })


class InvoiceViewSet(viewsets.ModelViewSet):
    queryset = Invoice.objects.all()
    serializer_class = InvoiceSerializer
    search_fields = ['name', 'customer_name']
    
    @action(detail=True, methods=['post'])
    def post_invoice(self, request, pk=None):
        invoice = self.get_object()
        try:
            invoice.action_invoice_post()
            return Response({'status': 'Invoice posted'})
        except ValueError as e:
            return Response({'error': str(e)}, status=400)
