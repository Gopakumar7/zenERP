from django.urls import path
from .views import HomeView, DashboardView, TrialBalanceView, ProfitLossView, BalanceSheetView, ReportingHubView, GeneralLedgerView, AgedPartnerBalanceView, AgedReceivableView, AgedPayableView, TaxReportView, ref_redirect

app_name = 'reporting'

urlpatterns = [
    path('', ReportingHubView.as_view(), name='reporting_home'),
    path('dashboard/', DashboardView.as_view(), name='reporting_dashboard'),
    path('trial-balance/', TrialBalanceView.as_view(), name='trial_balance'),
    path('profit-loss/', ProfitLossView.as_view(), name='profit_loss'),
    path('balance-sheet/', BalanceSheetView.as_view(), name='balance_sheet'),
    path('general-ledger/', GeneralLedgerView.as_view(), name='general_ledger'),
    path('aged-partner/', AgedPartnerBalanceView.as_view(), name='aged_partner'),
    path('aged-receivable/', AgedReceivableView.as_view(), name='aged_receivable'),
    path('aged-payable/', AgedPayableView.as_view(), name='aged_payable'),
    path('tax-report/', TaxReportView.as_view(), name='tax_report'),
    path('ref-redirect/<path:ref>/', ref_redirect, name='ref_redirect'),
]
