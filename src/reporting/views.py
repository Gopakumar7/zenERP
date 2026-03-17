from django.views.generic import TemplateView
from django.contrib import admin
from django.db.models import Sum
from django.db.models.functions import TruncMonth, ExtractYear
from django.utils import timezone as tz
import json
import datetime
import calendar
from dateutil.relativedelta import relativedelta
from django.db import models
from django.db.models import Q
from sales.models import SaleOrderLine, SaleOrder, Invoice, InvoiceLine

class ReportingDateMixin:
    """Mixin to handle date range selection and timeframe calculations across reports."""
    def get_reporting_context(self):
        today = datetime.date.today()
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
                try:
                    date_start = datetime.datetime.strptime(custom_start, '%Y-%m-%d').date()
                    date_end = datetime.datetime.strptime(custom_end, '%Y-%m-%d').date()
                except ValueError:
                    date_start = today.replace(month=1, day=1)
                    date_end = today
            else:
                date_start = today.replace(month=1, day=1)
                date_end = today
            duration = (date_end - date_start).days + 1
            prior_end = date_start - datetime.timedelta(days=1)
            prior_start = prior_end - datetime.timedelta(days=duration - 1)
        else: # Default: 'ytd'
            timeframe = 'ytd'
            date_start = today.replace(month=1, day=1)
            date_end = today
            prior_start = datetime.date(today.year - 1, 1, 1)
            try:
                prior_end = datetime.date(today.year - 1, today.month, today.day)
            except ValueError:
                prior_end = datetime.date(today.year - 1, today.month, 28)
                
        return {
            'today': today,
            'timeframe': timeframe,
            'date_start': date_start,
            'date_end': date_end,
            'prior_start': prior_start,
            'prior_end': prior_end,
        }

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

class DashboardView(ReportingDateMixin, TemplateView):
    template_name = "dashboard.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Enable Sidebar
        context['is_nav_sidebar_enabled'] = True
        context['available_apps'] = admin.site.get_app_list(self.request)
        
        # Apply Date Filtering Mixin
        dates = self.get_reporting_context()
        context.update(dates)
        
        today = dates['today']
        date_start = dates['date_start']
        date_end = dates['date_end']
        prior_start = dates['prior_start']
        prior_end = dates['prior_end']
        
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

        kpi_orders_so = SaleOrder.objects.filter(
            date_order__gte=to_aware(date_start), date_order__lte=to_aware(date_end),
            state__in=['sale', 'paid', 'done']
        ).count()
        
        kpi_orders_inv = Invoice.objects.filter(
            date_invoice__gte=to_aware(date_start), date_invoice__lte=to_aware(date_end),
            state__in=['posted', 'paid']
        ).filter(Q(origin__isnull=True) | Q(origin='')).count()
        
        kpi_orders = kpi_orders_so + kpi_orders_inv
        
        prior_orders_so = SaleOrder.objects.filter(
            date_order__gte=to_aware(prior_start), date_order__lte=to_aware(prior_end),
            state__in=['sale', 'paid', 'done']
        ).count()
        
        prior_orders_inv = Invoice.objects.filter(
            date_invoice__gte=to_aware(prior_start), date_invoice__lte=to_aware(prior_end),
            state__in=['posted', 'paid']
        ).filter(Q(origin__isnull=True) | Q(origin='')).count()
        
        prior_orders = prior_orders_so + prior_orders_inv
        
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
            m_name = datetime.date(selected_year, i, 1).strftime('%b')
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
        
        
        # 3. Top Products (Table) - Combined SO and Standalone Invoice lines
        from django.db.models import F
        
        so_lines = SaleOrderLine.objects.filter(
            order__state__in=['sale', 'paid', 'done'],
            order__date_order__year=selected_year
        ).values('product__name', 'product__default_code').annotate(
            total_qty=Sum('quantity'),
            total_val=Sum('subtotal')
        )

        inv_lines = InvoiceLine.objects.filter(
            invoice__state__in=['posted', 'paid'],
            invoice__date_invoice__year=selected_year
        ).filter(Q(invoice__origin__isnull=True) | Q(invoice__origin='')).values('product__name', 'product__default_code').annotate(
            total_qty=Sum('quantity'),
            total_val=Sum('price_subtotal')
        )
        
        # Merge results in Python
        combined_products = {}
        for line in so_lines:
            name = line['product__name']
            if name not in combined_products:
                combined_products[name] = {'product__name': name, 'product__default_code': line['product__default_code'], 'total_qty': 0, 'total_val': 0}
            combined_products[name]['total_qty'] += line['total_qty']
            combined_products[name]['total_val'] += line['total_val']
            
        for line in inv_lines:
            name = line['product__name']
            if name not in combined_products:
                combined_products[name] = {'product__name': name, 'product__default_code': line['product__default_code'], 'total_qty': 0, 'total_val': 0}
            combined_products[name]['total_qty'] += line['total_qty']
            combined_products[name]['total_val'] += line['total_val']
            
        top_products = sorted(combined_products.values(), key=lambda x: x['total_val'], reverse=True)[:5]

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

class TrialBalanceView(ReportingDateMixin, TemplateView):
    template_name = "reporting/trial_balance.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        dates = self.get_reporting_context()
        context.update(dates)
        date_end = dates['date_end']

        accounts = Account.objects.all().order_by('code')
        data = []
        total_debit = 0
        total_credit = 0

        for acc in accounts:
            totals = JournalItem.objects.filter(
                account=acc,
                entry__state='posted',
                entry__date__lte=date_end
            ).aggregate(Sum('debit'), Sum('credit'))
            
            debit = totals['debit__sum'] or 0
            credit = totals['credit__sum'] or 0
            if debit != 0 or credit != 0:
                data.append({'account': acc, 'debit': debit, 'credit': credit})
                total_debit += debit
                total_credit += credit

        context['data'] = data
        context['total_debit'] = total_debit
        context['total_credit'] = total_credit
        context['title'] = f"Trial Balance (As of {date_end})"
        return context

class ProfitLossView(ReportingDateMixin, TemplateView):
    template_name = "reporting/profit_loss.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        dates = self.get_reporting_context()
        context.update(dates)
        date_start = dates['date_start']
        date_end = dates['date_end']

        # Income
        income_accounts = Account.objects.filter(account_type__type='income')
        income_lines = []
        income_total = 0
        for acc in income_accounts:
            val = JournalItem.objects.filter(
                account=acc, entry__state='posted',
                entry__date__gte=date_start, entry__date__lte=date_end
            ).aggregate(Sum('credit'), Sum('debit'))
            amount = (val['credit__sum'] or 0) - (val['debit__sum'] or 0)
            if amount != 0:
                income_lines.append({'account': acc, 'amount': amount})
                income_total += amount

        # Expense
        expense_accounts = Account.objects.filter(account_type__type='expense')
        expense_lines = []
        expense_total = 0
        for acc in expense_accounts:
            val = JournalItem.objects.filter(
                account=acc, entry__state='posted',
                entry__date__gte=date_start, entry__date__lte=date_end
            ).aggregate(Sum('debit'), Sum('credit'))
            amount = (val['debit__sum'] or 0) - (val['credit__sum'] or 0)
            if amount != 0:
                expense_lines.append({'account': acc, 'amount': amount})
                expense_total += amount

        context['income_lines'] = income_lines
        context['income_total'] = income_total
        context['expense_lines'] = expense_lines
        context['expense_total'] = expense_total
        context['net_profit'] = income_total - expense_total
        context['title'] = f"Profit & Loss ({date_start} to {date_end})"
        return context

class BalanceSheetView(ReportingDateMixin, TemplateView):
    template_name = "reporting/balance_sheet.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        dates = self.get_reporting_context()
        context.update(dates)
        date_end = dates['date_end']
        
        # Helper for account balances
        def get_balance(acc_type, normal_dr=True):
            lines = []
            total = 0
            accounts = Account.objects.filter(account_type__type=acc_type)
            for acc in accounts:
                res = JournalItem.objects.filter(
                    account=acc, entry__state='posted', entry__date__lte=date_end
                ).aggregate(Sum('debit'), Sum('credit'))
                dr = res['debit__sum'] or 0
                cr = res['credit__sum'] or 0
                amount = (dr - cr) if normal_dr else (cr - dr)
                if amount != 0:
                    lines.append({'account': acc, 'amount': amount})
                    total += amount
            return lines, total

        # Assets (Debit normal)
        asset_lines, asset_total = get_balance('asset', True)
        receivable_lines, receivable_total = get_balance('receivable', True)
        bank_lines, bank_total = get_balance('bank', True)
        
        all_assets = asset_lines + receivable_lines + bank_lines
        total_assets = asset_total + receivable_total + bank_total

        # Liabilities (Credit normal)
        liab_lines, liab_total = get_balance('liability', False)
        payable_lines, payable_total = get_balance('payable', False)
        all_liabs = liab_lines + payable_lines
        total_liabs = liab_total + payable_total

        # Equity (Credit normal)
        equity_lines, equity_total = get_balance('equity', False)

        # Net Profit (for Current Year) - usually from start of year to date_end
        year_start = date_end.replace(month=1, day=1)
        inc = JournalItem.objects.filter(
            account__account_type__type='income', entry__state='posted',
            entry__date__gte=year_start, entry__date__lte=date_end
        ).aggregate(Sum('credit'), Sum('debit'))
        exp = JournalItem.objects.filter(
            account__account_type__type='expense', entry__state='posted',
            entry__date__gte=year_start, entry__date__lte=date_end
        ).aggregate(Sum('debit'), Sum('credit'))
        net_profit = (inc['credit__sum'] or 0) - (inc['debit__sum'] or 0) - ((exp['debit__sum'] or 0) - (exp['credit__sum'] or 0))

        context.update({
            'asset_lines': all_assets, 'asset_total': total_assets,
            'liab_lines': all_liabs, 'liab_total': total_liabs,
            'equity_lines': equity_lines, 'equity_total': equity_total,
            'net_profit': net_profit,
            'total_equity_and_profit': equity_total + net_profit,
            'total_liab_equity': total_liabs + equity_total + net_profit,
            'title': f"Balance Sheet (As of {date_end})"
        })
        return context

class GeneralLedgerView(ReportingDateMixin, TemplateView):
    template_name = "reporting/general_ledger.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        dates = self.get_reporting_context()
        context.update(dates)
        date_start = dates['date_start']
        date_end = dates['date_end']

        acc_id = self.request.GET.get('account')
        items = JournalItem.objects.filter(
            entry__state='posted',
            entry__date__gte=date_start,
            entry__date__lte=date_end
        )
        if acc_id:
            items = items.filter(account_id=acc_id)
        
        items = items.select_related('entry', 'account').order_by('entry__date', 'entry__name')
        
        context['items'] = items
        context['accounts'] = Account.objects.all().order_by('code')
        context['selected_account'] = int(acc_id) if acc_id else None
        context['title'] = f"General Ledger ({date_start} to {date_end})"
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

class AgedReceivableView(ReportingDateMixin, TemplateView):
    template_name = "reporting/aged_receivable.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        dates = self.get_reporting_context()
        context.update(dates)
        today = dates['date_end'] # Aging as of selected date
        
        # Receivables Only
        items = JournalItem.objects.filter(
             account__account_type__type='receivable',
             reconciled=False,
             entry__state='posted',
             entry__date__lte=today, # Items only up to that date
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

class AgedPayableView(ReportingDateMixin, TemplateView):
    template_name = "reporting/aged_payable.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        dates = self.get_reporting_context()
        context.update(dates)
        today = dates['date_end'] # Aging as of selected date
        
        # Payables Only
        items = JournalItem.objects.filter(
             account__account_type__type='payable',
             reconciled=False,
             entry__state='posted',
             entry__date__lte=today,
             amount_residual__gt=0
        ).select_related('entry', 'account', 'partner', 'vendor').order_by('entry__date')
        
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
                'partner': item.partner.name if item.partner else (item.vendor.name if item.vendor else "Unknown"),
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

class TaxReportView(ReportingDateMixin, TemplateView):
    template_name = "reporting/tax_report.html"
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        dates = self.get_reporting_context()
        context.update(dates)
        date_start = dates['date_start']
        date_end = dates['date_end']
        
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
                entry__journal__type='sale',
                entry__date__gte=date_start,
                entry__date__lte=date_end
            ).aggregate(Sum('credit'), Sum('debit'))
            collected_net = (collected_qs['credit__sum'] or 0) - (collected_qs['debit__sum'] or 0)
            
            # Tax Paid (Purchases)
            paid_qs = JournalItem.objects.filter(
                account=tax.account,
                entry__state='posted',
                entry__journal__type='purchase',
                entry__date__gte=date_start,
                entry__date__lte=date_end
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
