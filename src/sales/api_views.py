from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.http import HttpResponse
from .models import Customer, Invoice
from . import zatca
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

    @action(detail=True, methods=['post'])
    def zatca_compliance_check(self, request, pk=None):
        invoice = self.get_object()
        if invoice.state != 'posted':
            return Response({'error': 'Invoice must be posted before checking ZATCA compliance.'}, status=400)
            
        from core.models import CompanyConfiguration
        config = CompanyConfiguration.get_solo()
        
        # 1. Ensure UUID exists
        if not invoice.zatca_uuid:
            invoice.zatca_uuid = zatca.generate_uuid()
            
        # 2. Get Previous Invoice Hash for chaining
        prev_inv = Invoice.objects.filter(state='posted', zatca_hash__isnull=False).exclude(id=invoice.id).order_by('-date_invoice').first()
        prev_hash = prev_inv.zatca_hash if prev_inv else "NWZlY2ViOTZmN2FhNDBiNTk3YTY1MDQyNDQ4MDgwYTA="
        invoice.zatca_previous_hash = prev_hash
        
        # 3. Generate XML
        xml_content = zatca.generate_ubl_xml(invoice, previous_hash=prev_hash)
        
        # 4. Calculate Hash
        xml_hash = zatca.calculate_sha256(xml_content)
        invoice.zatca_hash = xml_hash
        
        # 5. Sign XML
        private_key = getattr(config, 'zatca_private_key', None) or 'MOCK_PRIVATE_KEY_123456789'
        sig = zatca.mock_sign_xml(xml_content, private_key)
        
        # 6. Generate QR Code
        is_simplified = invoice.customer is None or invoice.customer.customer_type == 'individual'
        vat_amount = sum(getattr(line, 'price_tax', 0) for line in invoice.lines.all())
        
        invoice.zatca_qr_code = zatca.generate_zatca_qr_code(
            seller_name=config.company_name,
            vat_number=getattr(config, 'zatca_vat_number', '310122345600003'),
            timestamp=invoice.date_invoice.isoformat(),
            total_amount=invoice.amount_total,
            vat_amount=vat_amount,
            xml_hash=xml_hash,
            signature=sig
        )
        
        invoice.zatca_xml = xml_content
        invoice.zatca_status = 'compliance_pending'
        invoice.zatca_error_log = ''
        invoice.save()
        
        return Response({
            'status': 'success',
            'zatca_status': invoice.zatca_status,
            'zatca_uuid': invoice.zatca_uuid,
            'zatca_hash': invoice.zatca_hash,
            'zatca_qr_code': invoice.zatca_qr_code
        })

    @action(detail=True, methods=['post'])
    def zatca_report_clear(self, request, pk=None):
        invoice = self.get_object()
        if invoice.zatca_status != 'compliance_pending':
            return Response({'error': 'Invoice compliance must be checked before submission.'}, status=400)
            
        is_simplified = invoice.customer is None or invoice.customer.customer_type == 'individual'
        if is_simplified:
            invoice.zatca_status = 'reported'
        else:
            invoice.zatca_status = 'cleared'
            
        invoice.save()
        return Response({
            'status': 'success',
            'zatca_status': invoice.zatca_status
        })

    @action(detail=True, methods=['get'])
    def download_zatca_xml(self, request, pk=None):
        invoice = self.get_object()
        if not invoice.zatca_xml:
            return Response({'error': 'XML is not generated yet. Run compliance check first.'}, status=400)
            
        response = HttpResponse(invoice.zatca_xml, content_type='application/xml')
        response['Content-Disposition'] = f'attachment; filename="{invoice.name}_zatca.xml"'
        return response


@api_view(['POST', 'GET'])
@permission_classes([IsAuthenticated])
def zatca_onboard_simulation(request):
    """Simulates generating a private/public key pair and mock CCSID/PCSID certificates for ZATCA."""
    from core.models import CompanyConfiguration
    config = CompanyConfiguration.get_solo()
    
    if request.method == 'POST':
        # Generate mock details
        config.zatca_private_key = "-----BEGIN EC PRIVATE KEY-----\nMOCK_PRIVATE_KEY_DATA_SAMPLE\n-----END EC PRIVATE KEY-----"
        config.zatca_public_key = "-----BEGIN PUBLIC KEY-----\nMOCK_PUBLIC_KEY_DATA_SAMPLE\n-----END PUBLIC KEY-----"
        config.zatca_compliance_csid = "MOCK_COMPLIANCE_CSID_CERTIFICATE_PEM_FORMAT"
        config.zatca_production_csid = "MOCK_PRODUCTION_CSID_CERTIFICATE_PEM_FORMAT"
        
        # Pull VAT/Address details if provided
        data = request.data
        if 'zatca_vat_number' in data:
            config.zatca_vat_number = data.get('zatca_vat_number')
        if 'zatca_building_no' in data:
            config.zatca_building_no = data.get('zatca_building_no')
        if 'zatca_street' in data:
            config.zatca_street = data.get('zatca_street')
        if 'zatca_district' in data:
            config.zatca_district = data.get('zatca_district')
        if 'zatca_city' in data:
            config.zatca_city = data.get('zatca_city')
        if 'zatca_postal_code' in data:
            config.zatca_postal_code = data.get('zatca_postal_code')
            
        config.save()
        
    return Response({
        'zatca_vat_number': getattr(config, 'zatca_vat_number', ''),
        'zatca_building_no': getattr(config, 'zatca_building_no', ''),
        'zatca_street': getattr(config, 'zatca_street', ''),
        'zatca_district': getattr(config, 'zatca_district', ''),
        'zatca_city': getattr(config, 'zatca_city', ''),
        'zatca_postal_code': getattr(config, 'zatca_postal_code', ''),
        'zatca_private_key': getattr(config, 'zatca_private_key', '')[:30] + '...',
        'zatca_public_key': getattr(config, 'zatca_public_key', '')[:30] + '...',
        'zatca_compliance_csid': getattr(config, 'zatca_compliance_csid', '')[:30] + '...',
        'zatca_production_csid': getattr(config, 'zatca_production_csid', '')[:30] + '...'
    })

