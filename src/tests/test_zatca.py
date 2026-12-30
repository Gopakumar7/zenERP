from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model
from sales.models import Customer, Invoice, InvoiceLine
from inventory.models import Product
from core.models import CompanyConfiguration
from sales import zatca
import base64

class ZATCATestCase(TestCase):
    def setUp(self):
        # 1. Setup User & Client
        User = get_user_model()
        self.user = User.objects.create_superuser(username='admin', password='password', email='admin@test.com')
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        
        # 2. Setup Company config
        self.config = CompanyConfiguration.get_solo()
        self.config.company_name = "Saudi Tech Company"
        self.config.zatca_vat_number = "310122345600003"
        self.config.zatca_building_no = "9988"
        self.config.zatca_street = "King Fahd Rd"
        self.config.zatca_district = "Al-Olaya"
        self.config.zatca_city = "Riyadh"
        self.config.zatca_postal_code = "12211"
        self.config.save()
        
        # 3. Setup Customer
        self.customer = Customer.objects.create(
            name="Ahmad KSA Customer",
            customer_type="company",
            tax_number="300000000000003"
        )
        
        # 4. Setup Product
        self.product = Product.objects.create(
            name="KSA Saudi Product 1",
            type="service",
            standard_price=100.00,
            minimum_cost=50.00
        )
        
        # 5. Create Invoice
        self.invoice = Invoice.objects.create(
            customer=self.customer,
            customer_name=self.customer.name,
            state="draft"
        )
        
        self.line = InvoiceLine.objects.create(
            invoice=self.invoice,
            product=self.product,
            quantity=2,
            price_unit=150.00,
            price_subtotal=300.00,
            price_tax=45.00,
            price_total=345.00
        )
        self.invoice.save()

    def test_uuid_generation(self):
        uid = zatca.generate_uuid()
        self.assertEqual(len(uid), 36)
        self.assertEqual(uid.count('-'), 4)

    def test_sha256_hashing(self):
        content = "<Invoice>Sample UBL Content</Invoice>"
        h1 = zatca.calculate_sha256(content)
        h2 = zatca.calculate_sha256(content)
        self.assertEqual(h1, h2)
        # Decode base64 to ensure valid digest
        decoded = base64.b64decode(h1)
        self.assertEqual(len(decoded), 32) # SHA-256 digest is 32 bytes

    def test_tlv_qr_code_packing(self):
        qr_b64 = zatca.generate_zatca_qr_code(
            seller_name="Saudi Tech Company",
            vat_number="310122345600003",
            timestamp="2026-06-08T12:00:00Z",
            total_amount="345.00",
            vat_amount="45.00",
            xml_hash="SAMPLE_XML_HASH_SHA256",
            signature="SAMPLE_SIGNATURE"
        )
        
        # Verify base64 decode
        decoded = base64.b64decode(qr_b64)
        # Check Tag 1 (Seller Name) identifier
        self.assertEqual(decoded[0], 1)
        # Length of Tag 1 value
        val_len = decoded[1]
        self.assertEqual(decoded[2:2+val_len], b"Saudi Tech Company")

    def test_ubl_xml_generation(self):
        xml_str = zatca.generate_ubl_xml(self.invoice)
        self.assertIn("<cbc:ID>", xml_str)
        self.assertIn("Saudi Tech Company", xml_str)
        self.assertIn("Ahmad KSA Customer", xml_str)
        self.assertIn("310122345600003", xml_str)
        self.assertIn("300000000000003", xml_str)
        self.assertIn("<cbc:LineExtensionAmount currencyID=\"SAR\">300.00</cbc:LineExtensionAmount>", xml_str)

    def test_api_compliance_onboard_simulation(self):
        # 1. Test Onboarding Setup URL
        url = reverse('api-zatca-onboard')
        response = self.client.post(url, {
            'zatca_vat_number': '310122345600999',
            'zatca_city': 'Jeddah'
        }, format='json')
        
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['zatca_vat_number'], '310122345600999')
        self.assertEqual(response.data['zatca_city'], 'Jeddah')
        self.assertIn('zatca_compliance_csid', response.data)
        
        # 2. Test compliance check action on posted invoice
        self.invoice.action_invoice_post()
        comp_url = reverse('api-invoice-zatca-compliance-check', args=[self.invoice.id])
        response = self.client.post(comp_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['zatca_status'], 'compliance_pending')
        
        # 3. Test report/clear action
        report_url = reverse('api-invoice-zatca-report-clear', args=[self.invoice.id])
        response = self.client.post(report_url)
        self.assertEqual(response.status_code, 200)
        self.assertIn(response.data['zatca_status'], ['cleared', 'reported'])
