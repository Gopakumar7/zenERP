import uuid
import hashlib
import base64
from decimal import Decimal
from django.utils import timezone

def generate_uuid():
    """Generates a UUID v4 standard string."""
    return str(uuid.uuid4())

def calculate_sha256(xml_content):
    """Calculates the SHA-256 base64 hash of XML content (canonical representation)."""
    if isinstance(xml_content, str):
        xml_content = xml_content.encode('utf-8')
    h = hashlib.sha256(xml_content).digest()
    return base64.b64encode(h).decode('utf-8')

def encode_tlv(tag, value):
    """Encodes a Tag-Length-Value field for ZATCA QR Code."""
    if isinstance(value, str):
        value_bytes = value.encode('utf-8')
    elif isinstance(value, bytes):
        value_bytes = value
    else:
        value_bytes = str(value).encode('utf-8')
    
    length = len(value_bytes)
    return bytes([tag, length]) + value_bytes

def generate_zatca_qr_code(seller_name, vat_number, timestamp, total_amount, vat_amount, xml_hash, signature, public_key=None, stamp_sig=None):
    """
    Generates base64-encoded TLV bytes for ZATCA QR Code.
    Tags:
      1: Seller Name
      2: Seller VAT Registration Number
      3: Timestamp
      4: Invoice Total (with VAT)
      5: VAT Amount
      6: XML Hash
      7: ECDSA Signature
      8: Public Key (Optional)
      9: Cryptographic Stamp Signature (Optional)
    """
    tlv = b''
    tlv += encode_tlv(1, seller_name)
    tlv += encode_tlv(2, vat_number)
    tlv += encode_tlv(3, timestamp)
    tlv += encode_tlv(4, str(total_amount))
    tlv += encode_tlv(5, str(vat_amount))
    tlv += encode_tlv(6, xml_hash)
    tlv += encode_tlv(7, signature)
    
    if public_key:
        tlv += encode_tlv(8, public_key)
    if stamp_sig:
        tlv += encode_tlv(9, stamp_sig)
        
    return base64.b64encode(tlv).decode('utf-8')

def mock_sign_xml(xml_content, private_key):
    """Generates a mock ECDSA signature (SHA256withECDSA) using invoice hash and private key."""
    xml_hash = calculate_sha256(xml_content)
    raw_sig_input = f"{xml_hash}:{private_key}"
    sig_digest = hashlib.sha256(raw_sig_input.encode('utf-8')).digest()
    # Mock base64 signature
    return base64.b64encode(sig_digest).decode('utf-8')

def generate_ubl_xml(invoice, previous_hash="NWZlY2ViOTZmN2FhNDBiNTk3YTY1MDQyNDQ4MDgwYTA="):
    """
    Generates Saudi Arabia UBL 2.1 XML structure for an invoice.
    Uses previous_hash for e-invoice chaining.
    """
    inv_uuid = invoice.zatca_uuid or generate_uuid()
    issue_date = invoice.date_invoice.strftime('%Y-%m-%d')
    issue_time = invoice.date_invoice.strftime('%H:%M:%S')
    
    # KSA invoice type code logic:
    # Standard = "0100000", Simplified = "0200000"
    # Credit/Debit note uses InvoiceTypeCode subtype, or matches type.
    is_simplified = invoice.customer is None or invoice.customer.customer_type == 'individual'
    invoice_type_code = "0200000" if is_simplified else "0100000"
    
    invoice_type = "388" # Tax Invoice
    if invoice.type == 'out_refund':
        invoice_type = "381" # Credit Note
        
    # Get Tax summary values
    total_tax = Decimal('0.0')
    total_subtotal = Decimal('0.0')
    for line in invoice.lines.all():
        total_tax += getattr(line, 'price_tax', Decimal('0.0'))
        total_subtotal += getattr(line, 'price_subtotal', Decimal('0.0'))
        
    total_with_tax = total_subtotal + total_tax
    
    # Seller info (from company configuration)
    from core.models import CompanyConfiguration
    config = CompanyConfiguration.get_solo()
    seller_name = config.company_name
    seller_vat = getattr(config, 'zatca_vat_number', '310122345600003') # Default/Mock KSA VAT
    
    # Simple XML template
    xml_tmpl = f"""<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
         xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
         xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
    <cbc:ProfileID>urn:fdc:peppol.eu:poacc:trns:invoice:3</cbc:ProfileID>
    <cbc:ID>{invoice.name}</cbc:ID>
    <cbc:UUID>{inv_uuid}</cbc:UUID>
    <cbc:IssueDate>{issue_date}</cbc:IssueDate>
    <cbc:IssueTime>{issue_time}</cbc:IssueTime>
    <cbc:InvoiceTypeCode name="{invoice_type_code}">{invoice_type}</cbc:InvoiceTypeCode>
    <cbc:DocumentCurrencyCode>SAR</cbc:DocumentCurrencyCode>
    <cbc:TaxCurrencyCode>SAR</cbc:TaxCurrencyCode>
    <cac:AdditionalDocumentReference>
        <cbc:ID>PIH</cbc:ID>
        <cbc:Attachment>
            <cbc:EmbeddedDocumentBinaryObject mimeCode="text/plain">{previous_hash}</cbc:EmbeddedDocumentBinaryObject>
        </cbc:Attachment>
    </cac:AdditionalDocumentReference>
    <cac:AccountingSupplierParty>
        <cac:Party>
            <cac:PartyIdentification>
                <cbc:ID schemeID="CRN">1010000000</cbc:ID>
            </cac:PartyIdentification>
            <cac:PartyName>
                <cbc:Name>{seller_name}</cbc:Name>
            </cac:PartyName>
            <cac:PostalAddress>
                <cbc:StreetName>{getattr(config, 'zatca_street', 'Prince Sultan Rd')}</cbc:StreetName>
                <cbc:BuildingNumber>{getattr(config, 'zatca_building_no', '1234')}</cbc:BuildingNumber>
                <cbc:PlotIdentification>4567</cbc:PlotIdentification>
                <cbc:CitySubdivisionName>{getattr(config, 'zatca_district', 'Al-Muruj')}</cbc:CitySubdivisionName>
                <cbc:CityName>{getattr(config, 'zatca_city', 'Riyadh')}</cbc:CityName>
                <cbc:PostalZone>{getattr(config, 'zatca_postal_code', '12281')}</cbc:PostalZone>
                <cac:Country>
                    <cbc:IdentificationCode>SA</cbc:IdentificationCode>
                </cac:Country>
            </cac:PostalAddress>
            <cac:PartyTaxScheme>
                <cbc:CompanyID>{seller_vat}</cbc:CompanyID>
                <cac:TaxScheme>
                    <cbc:ID>VAT</cbc:ID>
                </cac:TaxScheme>
            </cac:PartyTaxScheme>
        </cac:Party>
    </cac:AccountingSupplierParty>
    <cac:AccountingCustomerParty>
        <cac:Party>
            <cac:PartyName>
                <cbc:Name>{invoice.customer_name}</cbc:Name>
            </cac:PartyName>
            <cac:PartyTaxScheme>
                <cbc:CompanyID>{invoice.customer.tax_number if invoice.customer and invoice.customer.tax_number else '300000000000003'}</cbc:CompanyID>
                <cac:TaxScheme>
                    <cbc:ID>VAT</cbc:ID>
                </cac:TaxScheme>
            </cac:PartyTaxScheme>
        </cac:Party>
    </cac:AccountingCustomerParty>
    <cac:TaxTotal>
        <cbc:TaxAmount currencyID="SAR">{total_tax:.2f}</cbc:TaxAmount>
    </cac:TaxTotal>
    <cac:LegalMonetaryTotal>
        <cbc:LineExtensionAmount currencyID="SAR">{total_subtotal:.2f}</cbc:LineExtensionAmount>
        <cbc:TaxExclusiveAmount currencyID="SAR">{total_subtotal:.2f}</cbc:TaxExclusiveAmount>
        <cbc:TaxInclusiveAmount currencyID="SAR">{total_with_tax:.2f}</cbc:TaxInclusiveAmount>
        <cbc:PayableAmount currencyID="SAR">{total_with_tax:.2f}</cbc:PayableAmount>
    </cac:LegalMonetaryTotal>
"""
    # Append Lines
    for index, line in enumerate(invoice.lines.all(), 1):
        line_subtotal = getattr(line, 'price_subtotal', Decimal('0.0'))
        line_tax = getattr(line, 'price_tax', Decimal('0.0'))
        xml_tmpl += f"""    <cac:InvoiceLine>
        <cbc:ID>{index}</cbc:ID>
        <cbc:InvoicedQuantity unitCode="PCE">{line.quantity}</cbc:InvoicedQuantity>
        <cbc:LineExtensionAmount currencyID="SAR">{line_subtotal:.2f}</cbc:LineExtensionAmount>
        <cac:TaxTotal>
            <cbc:TaxAmount currencyID="SAR">{line_tax:.2f}</cbc:TaxAmount>
        </cac:TaxTotal>
        <cac:Item>
            <cbc:Name>{line.product.name}</cbc:Name>
        </cac:Item>
        <cac:Price>
            <cbc:PriceAmount currencyID="SAR">{line.price_unit:.2f}</cbc:PriceAmount>
        </cac:Price>
    </cac:InvoiceLine>
"""
    
    xml_tmpl += "</Invoice>"
    return xml_tmpl.strip()
