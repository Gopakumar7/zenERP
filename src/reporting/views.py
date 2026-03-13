from django.views.generic import TemplateView
from django.contrib import admin
from django.db.models import Sum
from django.db.models.functions import TruncMonth, ExtractYear
from django.utils import timezone as tz
import json
import datetime
import calendar
from dateutil.relativedelta import relativedelta
from sales.models import SaleOrderLine, SaleOrder

class HomeView(TemplateView):
    def get_template_names(self):
        if self.request.user.is_authenticated:
            return ["portal.html"]
        return ["splash.html"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.is_authenticated and self.request.user.is_staff:
            context['is_nav_sidebar_enabled'] = True
            context['available_apps'] = admin.site.get_app_list(self.request)
        return context

class ReportingHubView(TemplateView):
    template_name = "reporting/hub.html"

class DashboardView(TemplateView):
    template_name = "dashboard.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Enable Sidebar
        context['is_nav_sidebar_enabled'] = True
        context['available_apps'] = admin.site.get_app_list(self.request)
        
        today = datetime.date.today()
        
        # --- TIMEFRAME PARSING ---
        timeframe = self.request.GET.get('timeframe', 'ytd')
        
        if timeframe == 'yesterday':
            date_start = today - datetime.timedelta(days=1)
            date_end = date_start
            prior_start = date_start - datetime.timedelta(days=1)
            prior_end = prior_start
        elif timeframe == 'last_week':
            date_start = today - datetime.timedelta(days=today.weekday() + 7)
            date_end = date_start + datetime.timedelta(days=6)
            prior_start = date_start - datetime.timedelta(days=7)
            prior_end = date_end - datetime.timedelta(days=7)
        elif timeframe == 'last_month':
            first_day_this_month = today.replace(day=1)
            date_end = first_day_this_month - datetime.timedelta(days=1)
            date_start = date_end.replace(day=1)
            
            prior_end = date_start - datetime.timedelta(days=1)
            prior_start = prior_end.replace(day=1)
        elif timeframe == 'last_year':
            date_start = datetime.date(today.year - 1, 1, 1)
            date_end = datetime.date(today.year - 1, 12, 31)
            prior_start = datetime.date(today.year - 2, 1, 1)
            prior_end = datetime.date(today.year - 2, 12, 31)
        elif timeframe == 'custom':
            custom_start = self.request.GET.get('date_start')
            custom_end = self.request.GET.get('date_end')
            if custom_start and custom_end:
                date_start = datetime.datetime.strptime(custom_start, '%Y-%m-%d').date()
                date_end = datetime.datetime.strptime(custom_end, '%Y-%m-%d').date()
            else:
                date_start = today.replace(month=1, day=1)
                date_end = today
            
            # For custom, prior period is same length directly before
            duration = (date_end - date_start).days + 1
            prior_end = date_start - datetime.timedelta(days=1)
            prior_start = prior_end - datetime.timedelta(days=duration - 1)
        else: # Default: 'ytd'
            timeframe = 'ytd'
            date_start = today.replace(month=1, day=1)
            date_end = today
            prior_start = datetime.date(today.year - 1, 1, 1)
            
            # Either YTD length last year, or full year? Usually YTD vs YTD.
            # E.g. Jan 1 2026 to Mar 3 2026 ->  Jan 1 2025 to Mar 3 2025.
            try:
                prior_end = datetime.date(today.year - 1, today.month, today.day)
            except ValueError:
                # Leap year handling (Feb 29)
                prior_end = datetime.date(today.year - 1, today.month, 28)
                
        context['timeframe'] = timeframe
        context['date_start'] = date_start
        context['date_end'] = date_end
        context['prior_start'] = prior_start
        context['prior_end'] = prior_end
        
        # --- KPIS ---
        # 1. Total Revenue (Income - Current Year)
        # 2. Open Receivables
        # 3. Open Payables
        # 4. Inventory Value
        
        # helper to calc growth
        def calc_growth(current, prior):
            if current == 0 and prior == 0: return 0.0
            if prior == 0: return 100.0 if current > 0 else -100.0
            return round(float((current - prior) / abs(prior)) * 100.0, 1)

        # Revenue
        income_accts = Account.objects.filter(account_type__type='income')
        rev_curr = JournalItem.objects.filter(
            account__in=income_accts, entry__state='posted',
            entry__date__gte=date_start, entry__date__lte=date_end
        ).aggregate(Sum('credit'), Sum('debit'))
        revenue_total = (rev_curr['credit__sum'] or 0) - (rev_curr['debit__sum'] or 0)

        rev_prior = JournalItem.objects.filter(
            account__in=income_accts, entry__state='posted',
            entry__date__gte=prior_start, entry__date__lte=prior_end
        ).aggregate(Sum('credit'), Sum('debit'))
        prior_revenue_total = (rev_prior['credit__sum'] or 0) - (rev_prior['debit__sum'] or 0)
        
        revenue_growth = calc_growth(revenue_total, prior_revenue_total)

        # Gross Profit (Income - Expense)
        expense_accts = Account.objects.filter(account_type__type='expense')
        exp_curr = JournalItem.objects.filter(
            account__in=expense_accts, entry__state='posted',
            entry__date__gte=date_start, entry__date__lte=date_end
        ).aggregate(Sum('debit'), Sum('credit'))
        expense_total = (exp_curr['debit__sum'] or 0) - (exp_curr['credit__sum'] or 0)
        gross_profit = revenue_total - expense_total
        margin_pct = round((gross_profit / revenue_total * 100) if revenue_total > 0 else 0, 1)

        exp_prior = JournalItem.objects.filter(
            account__in=expense_accts, entry__state='posted',
            entry__date__gte=prior_start, entry__date__lte=prior_end
        ).aggregate(Sum('debit'), Sum('credit'))
        prior_expense_total = (exp_prior['debit__sum'] or 0) - (exp_prior['credit__sum'] or 0)
        prior_gross_profit = prior_revenue_total - prior_expense_total
        
        profit_growth = calc_growth(gross_profit, prior_gross_profit)

        # Orders — use aware datetimes for DateTimeField comparisons
        def to_aware(d):
            """Convert a date to a timezone-aware datetime at midnight."""
            return tz.make_aware(datetime.datetime.combine(d, datetime.time.min))

        kpi_orders = SaleOrder.objects.filter(
            date_order__gte=to_aware(date_start), date_order__lte=to_aware(date_end),
            state__in=['sale', 'done']
        ).count()
        
        prior_orders = SaleOrder.objects.filter(
            date_order__gte=to_aware(prior_start), date_order__lte=to_aware(prior_end),
            state__in=['sale', 'done']
        ).count()
        
        orders_growth = calc_growth(kpi_orders, prior_orders)

        # Receivables (Open Snapshot)
        recv_val = JournalItem.objects.filter(
            account__account_type__type='receivable',
            reconciled=False, entry__state='posted'
        ).aggregate(Sum('amount_residual'))
        receivables_total = recv_val['amount_residual__sum'] or 0
        
        context.update({
            'kpi_revenue': revenue_total,
            'kpi_revenue_growth': revenue_growth,
            'kpi_gross_profit': gross_profit,
            'kpi_gross_margin_pct': margin_pct,
            'kpi_profit_growth': profit_growth,
            'kpi_orders': kpi_orders,
            'kpi_orders_growth': orders_growth,
            'kpi_receivables': receivables_total,
        })
        # The end of context.update() is on 173
        
        
        # --- CHARTS ---
        
        # 1. Monthly Revenue vs Expense (Line Chart)
        from django.db.models.functions import TruncMonth, ExtractYear
        
        # Year Selection
        try:
            selected_year = int(self.request.GET.get('year', today.year))
        except ValueError:
            selected_year = today.year
            
        # Available Years
        available_years = JournalItem.objects.filter(entry__state='posted')\
            .annotate(year=ExtractYear('entry__date'))\
            .values_list('year', flat=True)\
            .distinct().order_by('-year')
        
        if not available_years:
            available_years = [today.year]
            
        context['selected_year'] = selected_year
        context['available_years'] = list(set(available_years)) # Unique
        context['available_years'].sort(reverse=True)

        monthly_data = JournalItem.objects.filter(
            entry__state='posted',
            entry__date__year=selected_year,
            account__account_type__type__in=['income', 'expense']
        ).annotate(month=TruncMonth('entry__date')).values('month', 'account__account_type__type').annotate(amount=Sum('credit') - Sum('debit')).order_by('month')
        
        data_map = {}
        # Pre-fill all months for smoother chart
        for i in range(1, 13):
            m_name = date(selected_year, i, 1).strftime('%b')
            data_map[m_name] = {'income': 0, 'expense': 0, 'margin': 0}
            
        for item in monthly_data:
            m = item['month'].strftime('%b')
            t = item['account__account_type__type']
            val = abs(item['amount']) # Expense is debit (neg), Income credit (pos)
            
            if m not in data_map: data_map[m] = {'income': 0, 'expense': 0, 'margin': 0}
            data_map[m][t] = float(val)
        
        # Calculate Gross Margin % per month
        for m in data_map:
            inc = data_map[m]['income']
            exp = data_map[m]['expense']
            data_map[m]['margin'] = inc - exp
            
        context['chart_finance_labels'] = list(data_map.keys())
        context['chart_finance_income'] = [v['income'] for v in data_map.values()]
        context['chart_finance_expense'] = [v['expense'] for v in data_map.values()]
        # 2. Receivables Aging Profiling (0-30, 31-60, 61-90, >90)
        open_receivables = JournalItem.objects.filter(
            account__account_type__type='receivable',
            reconciled=False, 
            entry__state='posted',
            amount_residual__gt=0
        ).select_related('entry')
        
        aging_buckets = {'0-30': 0, '31-60': 0, '61-90': 0, '90+': 0}
        
        for item in open_receivables:
            days = (today - item.entry.date).days
            if days <= 30:
                aging_buckets['0-30'] += float(item.amount_residual)
            elif days <= 60:
                aging_buckets['31-60'] += float(item.amount_residual)
            elif days <= 90:
                aging_buckets['61-90'] += float(item.amount_residual)
            else:
                aging_buckets['90+'] += float(item.amount_residual)
                
        context['chart_ar_aging_labels'] = list(aging_buckets.keys())
        context['chart_ar_aging_data'] = list(aging_buckets.values())
        
        
        # 3. Top Products (Table)
        # Based on Confirmed Sales Lines
        top_products = SaleOrderLine.objects.filter(
            order__state__in=['sale', 'done'],
            order__date_order__year=selected_year
        ).values('product__name').annotate(
            total_qty=Sum('quantity'),
            total_val=Sum('subtotal')
        ).order_by('-total_val')[:5]

        context['top_products'] = top_products
        
        # 4. Top Customers (Horizontal Bar)
        from django.db.models import Count
        top_partners = JournalItem.objects.filter(
            account__account_type__type='receivable',
            entry__state='posted',
            debit__gt=0 # Invoices
        ).values('partner__name').annotate(total=Sum('debit')).order_by('-total')[:5]
        
        context['chart_customer_labels'] = [p['partner__name'] or 'Cash Walk-in' for p in top_partners]
        context['chart_customer_data'] = [float(p['total']) for p in top_partners]
        
        return context

from accounts.models import Account, JournalItem

class TrialBalanceView(TemplateView):
    template_name = "reporting/trial_balance.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Group by Account, Sum Debit/Credit
        accounts = Account.objects.all().order_by('code')
        data = []
        total_debit = 0
        total_credit = 0
        
        for account in accounts:
            # Aggregate Journal Items
            items = JournalItem.objects.filter(account=account, entry__state='posted')
            debit = items.aggregate(Sum('debit'))['debit__sum'] or 0
            credit = items.aggregate(Sum('credit'))['credit__sum'] or 0
            
            if debit == 0 and credit == 0:
                continue
                
            balance = debit - credit
            data.append({
                'account': account,
                'debit': debit,
                'credit': credit,
                'balance': balance
            })
            total_debit += debit
            total_credit += credit
            
        context['data'] = data
        context['total_debit'] = total_debit
        context['total_credit'] = total_credit
        return context

class ProfitLossView(TemplateView):
    template_name = "reporting/profit_loss.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Income
        income_accounts = Account.objects.filter(account_type__type='income')
        income_total = 0
        income_lines = []
        for acct in income_accounts:
            val = JournalItem.objects.filter(account=acct, entry__state='posted').aggregate(Sum('credit'), Sum('debit'))
            net = (val['credit__sum'] or 0) - (val['debit__sum'] or 0)
            if net != 0:
                income_lines.append({'account': acct, 'amount': net})
                income_total += net
                
        # Expense
        expense_accounts = Account.objects.filter(account_type__type='expense')
        expense_total = 0
        expense_lines = []
        for acct in expense_accounts:
            val = JournalItem.objects.filter(account=acct, entry__state='posted').aggregate(Sum('debit'), Sum('credit'))
            net = (val['debit__sum'] or 0) - (val['credit__sum'] or 0) # Expense is Debit normal
            if net != 0:
                expense_lines.append({'account': acct, 'amount': net})
                expense_total += net
                
        context['income_lines'] = income_lines
        context['income_total'] = income_total
        context['expense_lines'] = expense_lines
        context['expense_total'] = expense_total
        context['net_profit'] = income_total - expense_total
        return context

class BalanceSheetView(TemplateView):
    template_name = "reporting/balance_sheet.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Calculate Net Profit (Retained Earnings)
        # Simple for now: (Income - Expense)
        # Ideally this should be calculated thoroughly or linked to Equity
        
        # Assets
        asset_accounts = Account.objects.filter(account_type__type__in=['asset', 'receivable', 'bank', 'cash'])
        asset_lines = []
        asset_total = 0
        for acct in asset_accounts:
             val = JournalItem.objects.filter(account=acct, entry__state='posted').aggregate(Sum('debit'), Sum('credit'))
             net = (val['debit__sum'] or 0) - (val['credit__sum'] or 0)
             if net != 0:
                 asset_lines.append({'account': acct, 'amount': net})
                 asset_total += net
        
        # Liabilities
        liab_accounts = Account.objects.filter(account_type__type__in=['liability', 'payable', 'credit_card'])
        liab_lines = []
        liab_total = 0
        for acct in liab_accounts:
             val = JournalItem.objects.filter(account=acct, entry__state='posted').aggregate(Sum('credit'), Sum('debit'))
             net = (val['credit__sum'] or 0) - (val['debit__sum'] or 0)
             if net != 0:
                 liab_lines.append({'account': acct, 'amount': net})
                 liab_total += net

        # Equity
        equity_accounts = Account.objects.filter(account_type__type='equity')
        equity_lines = []
        equity_total = 0
        for acct in equity_accounts:
             val = JournalItem.objects.filter(account=acct, entry__state='posted').aggregate(Sum('credit'), Sum('debit'))
             net = (val['credit__sum'] or 0) - (val['debit__sum'] or 0)
             if net != 0:
                 equity_lines.append({'account': acct, 'amount': net})
                 equity_total += net
        
        # Current Year Earnings (Net Profit)
        # Fetch directly from P&L logic
        income_sum = JournalItem.objects.filter(account__account_type__type='income', entry__state='posted').aggregate(Sum('credit'), Sum('debit'))
        inc = (income_sum['credit__sum'] or 0) - (income_sum['debit__sum'] or 0)
        
        expense_sum = JournalItem.objects.filter(account__account_type__type='expense', entry__state='posted').aggregate(Sum('debit'), Sum('credit'))
        exp = (expense_sum['debit__sum'] or 0) - (expense_sum['credit__sum'] or 0)
        
        net_profit = inc - exp
        total_equity_and_profit = equity_total + net_profit
        
        context['asset_total'] = asset_total
        context['liab_lines'] = liab_lines
        context['liab_total'] = liab_total
        context['equity_lines'] = equity_lines
        context['equity_total'] = equity_total
        context['net_profit'] = net_profit
        context['total_equity_and_profit'] = total_equity_and_profit
        context['total_liab_equity'] = liab_total + total_equity_and_profit
        
        return context

class GeneralLedgerView(TemplateView):
    template_name = "reporting/general_ledger.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        items = JournalItem.objects.filter(entry__state='posted').select_related('account', 'entry', 'entry__journal').order_by('entry__date', 'entry__name')
        
        # Optional: Filtering
        account_id = self.request.GET.get('account')
        if account_id:
            items = items.filter(account_id=account_id)
            
        context['items'] = items
        context['accounts'] = Account.objects.all().order_by('code')
        context['selected_account'] = int(account_id) if account_id else None
        
        return context

from datetime import date
class AgedPartnerBalanceView(TemplateView):
    template_name = "reporting/aged_partner_balance.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = date.today()
        
        # Fetch Open Items (AR/AP)
        # account_type__type__in=['receivable', 'payable']
        # reconciled=False
        items = JournalItem.objects.filter(
             account__account_type__type__in=['receivable', 'payable'],
             reconciled=False,
             entry__state='posted'
        ).select_related('entry', 'account', 'partner').order_by('entry__date')
        
        report_data = []
        total_residual = 0
        
        for item in items:
            days_overdue = (today - item.entry.date).days
            
            # Color Coding Logic
            row_color = ""
            if days_overdue > 10:
                row_color = "bg-red-100 text-red-800" # Red
            elif days_overdue >= 5:
                row_color = "bg-yellow-100 text-yellow-800" # Yellow
            else:
                row_color = "bg-green-100 text-green-800" # Green
                
            report_data.append({
                'date': item.entry.date,
                'partner': item.partner.name if item.partner else "Unknown",
                'ref': item.entry.ref,
                'account': item.account.name,
                'amount_original': item.debit - item.credit, # Net Amount
                'amount_residual': item.amount_residual,
                'days': days_overdue,
                'color_class': row_color
            })
            total_residual += item.amount_residual
            
        context['items'] = report_data
        context['total_residual'] = total_residual
        return context

class AgedReceivableView(TemplateView):
    template_name = "reporting/aged_receivable.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = date.today()
        
        # Receivables Only
        items = JournalItem.objects.filter(
             account__account_type__type='receivable',
             reconciled=False,
             entry__state='posted',
             amount_residual__gt=0
        ).select_related('entry', 'account', 'partner').order_by('entry__date')
        
        report_data = []
        total_residual = 0
        
        for item in items:
            days_overdue = (today - item.entry.date).days
            row_color = ""
            if days_overdue > 10:
                row_color = "bg-red-100 text-red-800"
            elif days_overdue >= 5:
                row_color = "bg-yellow-100 text-yellow-800"
            else:
                row_color = "bg-green-100 text-green-800"
                
            report_data.append({
                'date': item.entry.date,
                'partner': item.partner.name if item.partner else "Unknown",
                'ref': item.entry.ref,
                'account': item.account.name,
                'amount_original': item.debit - item.credit,
                'amount_residual': item.amount_residual,
                'days': days_overdue,
                'color_class': row_color
            })
            total_residual += item.amount_residual
            
        context['title'] = "Aged Receivables"
        context['items'] = report_data
        context['total_residual'] = total_residual
        return context

class AgedPayableView(TemplateView):
    template_name = "reporting/aged_payable.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = date.today()
        
        # Payables Only
        items = JournalItem.objects.filter(
             account__account_type__type='payable',
             reconciled=False,
             entry__state='posted',
             amount_residual__gt=0
        ).select_related('entry', 'account', 'partner').order_by('entry__date')
        
        report_data = []
        total_residual = 0
        
        for item in items:
            days_overdue = (today - item.entry.date).days
            row_color = ""
            if days_overdue > 10:
                row_color = "bg-red-100 text-red-800"
            elif days_overdue >= 5:
                row_color = "bg-yellow-100 text-yellow-800"
            else:
                row_color = "bg-green-100 text-green-800"
                
            report_data.append({
                'date': item.entry.date,
                'partner': item.partner.name if item.partner else "Unknown",
                'ref': item.entry.ref,
                'account': item.account.name,
                'amount_original': item.credit - item.debit, # Credit normal for payables (positive liability)
                'amount_residual': item.amount_residual,
                'days': days_overdue,
                'color_class': row_color
            })
            total_residual += item.amount_residual
            
        context['title'] = "Aged Payables"
        context['items'] = report_data
        context['total_residual'] = total_residual
        return context

class TaxReportView(TemplateView):
    template_name = "reporting/tax_report.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from accounts.models import Tax
        
        # We need to find all Taxes that are actively linked to an account
        taxes = Tax.objects.exclude(account__isnull=True).select_related('account')
        
        tax_lines = []
        total_collected = 0
        total_paid = 0
        
        for tax in taxes:
            # Query the GL for this tax's account
            # Sale journals usually represent out-bound tax (Collected/Payable to Gov) -> Normal balance is Credit
            # Purchase journals usually represent in-bound tax (Paid/Receivable from Gov) -> Normal balance is Debit
            
            # Tax Collected (Sales)
            collected_qs = JournalItem.objects.filter(
                account=tax.account,
                entry__state='posted',
                entry__journal__type='sale'
            ).aggregate(Sum('credit'), Sum('debit'))
            collected_net = (collected_qs['credit__sum'] or 0) - (collected_qs['debit__sum'] or 0)
            
            # Tax Paid (Purchases)
            paid_qs = JournalItem.objects.filter(
                account=tax.account,
                entry__state='posted',
                entry__journal__type='purchase'
            ).aggregate(Sum('debit'), Sum('credit'))
            paid_net = (paid_qs['debit__sum'] or 0) - (paid_qs['credit__sum'] or 0)
            
            # Only show if there's activity
            if collected_net != 0 or paid_net != 0:
                tax_lines.append({
                    'tax': tax,
                    'account_name': tax.account.name,
                    'collected': collected_net,
                    'paid': paid_net,
                    'net_due': collected_net - paid_net  # Positive means owe gov, Negative means gov owes us
                })
                
                total_collected += collected_net
                total_paid += paid_net
                
        context['title'] = "Tax Report (Collected vs Paid)"
        context['tax_lines'] = tax_lines
        context['total_collected'] = total_collected
        context['total_paid'] = total_paid
        context['total_net_due'] = total_collected - total_paid
        
        return context
