from django.test import TestCase
from decimal import Decimal
from accounts.models import Account, AccountType, Journal, JournalEntry, JournalItem
from purchase.models import Vendor
from django.utils import timezone

class ReconciliationUnitTest(TestCase):
    def setUp(self):
        # Setup basic accounts
        self.at_payable, _ = AccountType.objects.get_or_create(code="payable", defaults={'name': "Payable", 'type': "payable"})
        self.acc_payable, _ = Account.objects.get_or_create(code="210000", defaults={'name': "Main Payable", 'account_type': self.at_payable})
        
        self.at_exp, _ = AccountType.objects.get_or_create(code="expense", defaults={'name': "Expense", 'type': "expense"})
        self.acc_exp, _ = Account.objects.get_or_create(code="600000", defaults={'name': "Main Expense", 'account_type': self.at_exp})

        self.journal, _ = Journal.objects.get_or_create(code="PURCH", defaults={'name': "Purchase Journal", 'type': 'purchase'})
        
        self.vendor, _ = Vendor.objects.get_or_create(name="Unit Test Vendor")

    def create_item(self, amount, is_debit, ref="REF"):
        entry = JournalEntry.objects.create(
            date=timezone.now().date(),
            journal=self.journal,
            ref=ref,
            state='posted'
        )
        return JournalItem.objects.create(
            entry=entry,
            account=self.acc_payable,
            debit=amount if is_debit else 0,
            credit=0 if is_debit else amount,
            vendor=self.vendor
        )

    def test_full_reconcile(self):
        """Test matching two items of exactly equal amount."""
        bill_item = self.create_item(Decimal('500.00'), False, "BILL/1") # Credit Payable
        pay_item = self.create_item(Decimal('500.00'), True, "PAY/1")    # Debit Payable
        
        self.assertEqual(bill_item.amount_residual, Decimal('500.00'))
        self.assertFalse(bill_item.reconciled)
        
        bill_item.reconcile_with(pay_item)
        
        bill_item.refresh_from_db()
        pay_item.refresh_from_db()
        
        self.assertEqual(bill_item.amount_residual, Decimal('0.00'))
        self.assertTrue(bill_item.reconciled)
        self.assertEqual(pay_item.amount_residual, Decimal('0.00'))
        self.assertTrue(pay_item.reconciled)

    def test_partial_reconcile(self):
        """Test matching partial amounts."""
        bill_item = self.create_item(Decimal('1000.00'), False, "BILL/2")
        pay_item = self.create_item(Decimal('400.00'), True, "PAY/2")
        
        bill_item.reconcile_with(pay_item)
        
        bill_item.refresh_from_db()
        pay_item.refresh_from_db()
        
        self.assertEqual(bill_item.amount_residual, Decimal('600.00'))
        self.assertFalse(bill_item.reconciled)
        self.assertEqual(pay_item.amount_residual, Decimal('0.00'))
        self.assertTrue(pay_item.reconciled)
        
        # Another payment for the remainder
        pay_item2 = self.create_item(Decimal('600.00'), True, "PAY/3")
        bill_item.reconcile_with(pay_item2)
        
        bill_item.refresh_from_db()
        self.assertEqual(bill_item.amount_residual, Decimal('0.00'))
        self.assertTrue(bill_item.reconciled)

    def test_reconcile_mismatch_account(self):
        """Verify error when matching items from different accounts."""
        acc_other, _ = Account.objects.get_or_create(code="210001", defaults={'name': "Other Payable", 'account_type': self.at_payable})
        item1 = self.create_item(Decimal('100.00'), False)
        
        entry2 = JournalEntry.objects.create(date=timezone.now().date(), journal=self.journal, state='posted')
        item2 = JournalItem.objects.create(
            entry=entry2,
            account=acc_other,
            debit=100.00,
            credit=0
        )
        
        with self.assertRaises(ValueError):
            item1.reconcile_with(item2)

    def test_residual_initialization(self):
        """Verify amount_residual is set on save for new items."""
        item = self.create_item(Decimal('123.45'), False)
        self.assertEqual(item.amount_residual, Decimal('123.45'))
        self.assertFalse(item.reconciled)
