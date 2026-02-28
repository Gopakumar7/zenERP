from django.views.generic import TemplateView
from django.contrib import admin
from django.db.models import Sum
from django.db.models.functions import TruncMonth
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
        
        today = date.today()
        
        # --- KPIS ---
        # 1. Total Revenue (Income - Current Year)
        # 2. Open Receivables
        # 3. Open Payables
        # 4. Inventory Value
        
        # Revenue
        income_accts = Account.objects.filter(account_type__type='income')
        revenue_val = JournalItem.objects.filter(
            account__in=income_accts, 
            entry__state='posted',
            entry__date__year=today.year
        ).aggregate(Sum('credit'), Sum('debit'))
        
        revenue_total = (revenue_val['credit__sum'] or 0) - (revenue_val['debit__sum'] or 0)
        
        # Receivables (Open)
        recv_val = JournalItem.objects.filter(
            account__account_type__type='receivable',
            reconciled=False, 
            entry__state='posted'
        ).aggregate(Sum('amount_residual'))
        receivables_total = recv_val['amount_residual__sum'] or 0
        
        # Payables (Open)
        pay_val = JournalItem.objects.filter(
            account__account_type__type='payable',
            reconciled=False, 
            entry__state='posted'
        ).aggregate(Sum('amount_residual'))
        payables_total = pay_val['amount_residual__sum'] or 0
        
        # 4. Inventory Value
        # Sum of (Quantity * Standard Price)
        # Note: This requires loop in Python or complex F-expression if price is on Product
        from inventory.models import StockQuant
        from django.db.models import F
        
        quants = StockQuant.objects.filter(location__usage='internal').select_related('product')
        inventory_total = sum(q.quantity * q.product.standard_price for q in quants)

        # 5. Total Orders (KPIS)
        kpi_orders = SaleOrder.objects.filter(
            date_order__year=today.year,
            state__in=['sale', 'done']
        ).count()
        
        context.update({
            'kpi_revenue': revenue_total,
            'kpi_receivables': receivables_total,
            'kpi_payables': payables_total,
            'kpi_inventory': inventory_total,
            'kpi_orders': kpi_orders,
        })
        
        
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
            data_map[m_name] = {'income': 0, 'expense': 0}
            
        for item in monthly_data:
            m = item['month'].strftime('%b')
            t = item['account__account_type__type']
            val = abs(item['amount']) # Expense is debit (neg), Income credit (pos)
            
            if m not in data_map: data_map[m] = {'income': 0, 'expense': 0}
            data_map[m][t] = float(val)
            
        context['chart_finance_labels'] = list(data_map.keys())
        context['chart_finance_income'] = [v['income'] for v in data_map.values()]
        context['chart_finance_expense'] = [v['expense'] for v in data_map.values()]
        
        # 2. Inventory by Category (Doughnut)
        stock_by_cat = {}
        for q in quants:
            cat = q.product.category or "Uncategorized"
            val = float(q.quantity * q.product.standard_price)
            stock_by_cat[cat] = stock_by_cat.get(cat, 0) + val
            
        context['chart_stock_labels'] = list(stock_by_cat.keys())
        context['chart_stock_data'] = list(stock_by_cat.values())
        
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
        
        # 3. Top Customers (Bar) - Keeping for potential use or reference
        from django.db.models import Count
        top_partners = JournalItem.objects.filter(
            account__account_type__type='receivable',
            entry__state='posted',
            debit__gt=0 # Invoices
        ).values('partner__name').annotate(total=Sum('debit')).order_by('-total')[:5]
        
        context['chart_customer_labels'] = [p['partner__name'] for p in top_partners]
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
