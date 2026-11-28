"""
General Ledger Services

Core accounting logic for:
- Account balance calculations
- Journal entry posting and reversal
- Trial balance generation
- Financial statement preparation
- Period closing and balance finalization
"""

import uuid
from decimal import Decimal, ROUND_HALF_UP
from datetime import date, datetime, timedelta
from django.db import transaction, models
from django.db.models import Sum, Q, Case, When, F, DecimalField
from django.utils import timezone

from .models import (
    Account, AccountType, JournalEntry, JournalEntryLine, 
    AccountBalance, FiscalPeriod
)
from tenants.models import Tenant, Branch
from accounts.models import User


def get_account_balance(account, as_of_date=None):
    """
    Get the current balance of an account as of a specific date.
    
    Args:
        account: Account instance
        as_of_date: Date to calculate balance as of (default: today)
    
    Returns:
        dict with 'amount', 'side' (DEBIT/CREDIT), 'formatted'
    """
    if as_of_date is None:
        as_of_date = timezone.localdate()
    
    # Get all posted lines for this account up to the date
    lines = JournalEntryLine.objects.filter(
        tenant=account.tenant,
        account=account,
        journal_entry__status=JournalEntry.Status.POSTED,
        journal_entry__date__lte=as_of_date
    )
    
    if account.branch_id:
        lines = lines.filter(journal_entry__branch=account.branch)
    
    aggregates = lines.aggregate(
        total_debit=Sum("debit"),
        total_credit=Sum("credit")
    )
    
    total_debit = aggregates["total_debit"] or Decimal("0")
    total_credit = aggregates["total_credit"] or Decimal("0")
    
    # Add opening balance
    if account.opening_balance and account.opening_balance_date <= as_of_date:
        if account.opening_balance_side == "DEBIT":
            total_debit += account.opening_balance
        else:
            total_credit += account.opening_balance
    
    # Calculate net balance
    if total_debit >= total_credit:
        balance_amount = total_debit - total_credit
        balance_side = "DEBIT"
    else:
        balance_amount = total_credit - total_debit
        balance_side = "CREDIT"
    
    return {
        "amount": balance_amount,
        "side": balance_side,
        "formatted": f"{balance_amount:.2f} {balance_side}",
        "total_debit": total_debit,
        "total_credit": total_credit,
    }


def get_account_balance_for_period(account, period_start, period_end):
    """
    Get account balance for a specific period.
    """
    lines = JournalEntryLine.objects.filter(
        tenant=account.tenant,
        account=account,
        journal_entry__status=JournalEntry.Status.POSTED,
        journal_entry__date__gte=period_start,
        journal_entry__date__lte=period_end
    )
    
    if account.branch_id:
        lines = lines.filter(journal_entry__branch=account.branch)
    
    aggregates = lines.aggregate(
        period_debit=Sum("debit"),
        period_credit=Sum("credit")
    )
    
    period_debit = aggregates["period_debit"] or Decimal("0")
    period_credit = aggregates["period_credit"] or Decimal("0")
    
    return {
        "period_debit": period_debit,
        "period_credit": period_credit,
        "net_movement": period_debit - period_credit,
    }


def update_account_balances_for_entry(journal_entry):
    """
    Update account balances when a journal entry is posted.
    This is called after a journal entry is posted.
    """
    # For now, we rely on real-time calculation via get_account_balance
    # In the future, we can add cached balances here for performance
    pass


def create_reversing_entry(original_entry, user, reason):
    """
    Create a reversing journal entry for an existing posted entry.
    """
    if original_entry.status != JournalEntry.Status.POSTED:
        raise ValueError("Only posted entries can be reversed.")
    
    with transaction.atomic():
        # Create reversal entry
        reversal = JournalEntry.objects.create(
            tenant=original_entry.tenant,
            branch=original_entry.branch,
            entry_number=f"REV-{original_entry.entry_number}",
            date=timezone.localdate(),
            reference=f"Reversal of {original_entry.entry_number}",
            description=f"Reversal: {original_entry.description}. Reason: {reason}",
            source=JournalEntry.Source.ADJUSTMENT,
            source_object_type="JournalEntry",
            source_object_id=original_entry.id,
            status=JournalEntry.Status.DRAFT,
            created_by=user,
            period=original_entry.period,
            fiscal_year=original_entry.fiscal_year,
            original_entry=original_entry,
        )
        
        # Create reversed lines (swap debit/credit)
        for line in original_entry.lines.all():
            JournalEntryLine.objects.create(
                tenant=original_entry.tenant,
                journal_entry=reversal,
                account=line.account,
                line_number=line.line_number,
                description=f"Reversal: {line.description}",
                debit=line.credit,  # Swap
                credit=line.debit,  # Swap
                cost_center=line.cost_center,
                project=line.project,
                department=line.department,
            )
        
        reversal.recalculate_totals()
        reversal.post(user)
        
        # Mark original as reversed
        original_entry.status = JournalEntry.Status.REVERSED
        original_entry.reversed_by = user
        original_entry.reversed_at = timezone.now()
        original_entry.reversal_reason = reason
        original_entry.save(update_fields=["status", "reversed_by", "reversed_at", "reversal_reason", "updated_at"])
        
        return reversal


def finalize_period_balances(fiscal_period):
    """
    Finalize account balances for a fiscal period.
    """
    accounts = Account.objects.filter(
        tenant=fiscal_period.tenant,
        branch=fiscal_period.branch,
        is_active=True
    )
    
    for account in accounts:
        balance_data = get_account_balance(account, fiscal_period.period_end)
        period_data = get_account_balance_for_period(account, fiscal_period.period_start, fiscal_period.period_end)
        
        # Get or create balance record
        balance, created = AccountBalance.objects.get_or_create(
            tenant=fiscal_period.tenant,
            branch=fiscal_period.branch,
            account=account,
            period_type=AccountBalance.PeriodType.MONTHLY,
            period_start=fiscal_period.period_start,
            defaults={
                "period_end": fiscal_period.period_end,
                "opening_balance": Decimal("0"),
                "opening_balance_side": "DEBIT",
            }
        )
        
        if created:
            # Calculate opening balance (balance at period start - 1 day)
            opening = get_account_balance(account, fiscal_period.period_start - timedelta(days=1))
            balance.opening_balance = opening["amount"]
            balance.opening_balance_side = opening["side"]
        
        balance.period_debit = period_data["period_debit"]
        balance.period_credit = period_data["period_credit"]
        balance.closing_balance = balance_data["amount"]
        balance.closing_balance_side = balance_data["side"]
        balance.is_finalized = True
        balance.finalized_at = timezone.now()
        balance.finalized_by = fiscal_period.closed_by
        balance.save()


def generate_trial_balance(tenant, branch=None, as_of_date=None, include_zero_balances=False):
    """
    Generate a trial balance report.
    
    Args:
        tenant: Tenant instance
        branch: Optional Branch instance
        as_of_date: Date for trial balance (default: today)
        include_zero_balances: Whether to include accounts with zero balance
    
    Returns:
        dict with trial balance data
    """
    if as_of_date is None:
        as_of_date = timezone.localdate()
    
    accounts = Account.objects.filter(
        tenant=tenant,
        is_active=True
    ).order_by("code")
    
    if branch:
        accounts = accounts.filter(branch=branch)
    
    trial_balance_lines = []
    total_debits = Decimal("0")
    total_credits = Decimal("0")
    
    for account in accounts:
        balance = get_account_balance(account, as_of_date)
        
        if not include_zero_balances and balance["amount"] == 0:
            continue
        
        line = {
            "account": account,
            "account_code": account.code,
            "account_name": account.name,
            "account_type": account.account_type,
            "debit": balance["amount"] if balance["side"] == "DEBIT" else Decimal("0"),
            "credit": balance["amount"] if balance["side"] == "CREDIT" else Decimal("0"),
        }
        
        trial_balance_lines.append(line)
        total_debits += line["debit"]
        total_credits += line["credit"]
    
    return {
        "as_of_date": as_of_date,
        "branch": branch,
        "lines": trial_balance_lines,
        "total_debits": total_debits,
        "total_credits": total_credits,
        "is_balanced": total_debits == total_credits,
        "difference": total_debits - total_credits,
    }


def generate_profit_loss(tenant, branch=None, period_start=None, period_end=None, compare_period=None):
    """
    Generate Profit & Loss Statement (Income Statement).
    """
    if period_start is None:
        period_start = date.today().replace(day=1)
    if period_end is None:
        period_end = date.today()
    
    accounts = Account.objects.filter(
        tenant=tenant,
        is_active=True,
        account_type__in=[AccountType.REVENUE, AccountType.EXPENSE, AccountType.COGS]
    ).order_by("account_type", "code")
    
    if branch:
        accounts = accounts.filter(branch=branch)
    
    revenue_lines = []
    expense_lines = []
    cogs_lines = []
    
    total_revenue = Decimal("0")
    total_cogs = Decimal("0")
    total_expenses = Decimal("0")
    
    for account in accounts:
        balance = get_account_balance_for_period(account, period_start, period_end)
        net_movement = balance["net_movement"]
        
        if net_movement == 0:
            continue
        
        line = {
            "account": account,
            "account_code": account.code,
            "account_name": account.name,
            "amount": abs(net_movement),
        }
        
        if account.account_type == AccountType.REVENUE:
            # Revenue normally has credit balance (negative net_movement = revenue)
            revenue_amount = -net_movement if net_movement < 0 else net_movement
            line["amount"] = abs(revenue_amount)
            revenue_lines.append(line)
            total_revenue += line["amount"]
        elif account.account_type == AccountType.COGS:
            # COGS normally has debit balance
            cogs_amount = net_movement if net_movement > 0 else -net_movement
            line["amount"] = abs(cogs_amount)
            cogs_lines.append(line)
            total_cogs += line["amount"]
        elif account.account_type == AccountType.EXPENSE:
            # Expenses normally have debit balance
            expense_amount = net_movement if net_movement > 0 else -net_movement
            line["amount"] = abs(expense_amount)
            expense_lines.append(line)
            total_expenses += line["amount"]
    
    gross_profit = total_revenue - total_cogs
    net_profit = gross_profit - total_expenses
    
    return {
        "period_start": period_start,
        "period_end": period_end,
        "branch": branch,
        "revenue_lines": revenue_lines,
        "cogs_lines": cogs_lines,
        "expense_lines": expense_lines,
        "total_revenue": total_revenue,
        "total_cogs": total_cogs,
        "gross_profit": gross_profit,
        "total_expenses": total_expenses,
        "net_profit": net_profit,
    }


def generate_balance_sheet(tenant, branch=None, as_of_date=None):
    """
    Generate Balance Sheet.
    """
    if as_of_date is None:
        as_of_date = timezone.localdate()
    
    accounts = Account.objects.filter(
        tenant=tenant,
        is_active=True,
        account_type__in=[AccountType.ASSET, AccountType.LIABILITY, AccountType.EQUITY]
    ).order_by("account_type", "code")
    
    if branch:
        accounts = accounts.filter(branch=branch)
    
    asset_lines = []
    liability_lines = []
    equity_lines = []
    
    total_assets = Decimal("0")
    total_liabilities = Decimal("0")
    total_equity = Decimal("0")
    
    for account in accounts:
        balance = get_account_balance(account, as_of_date)
        
        if balance["amount"] == 0:
            continue
        
        line = {
            "account": account,
            "account_code": account.code,
            "account_name": account.name,
            "amount": balance["amount"],
            "side": balance["side"],
        }
        
        if account.account_type == AccountType.ASSET:
            asset_lines.append(line)
            total_assets += balance["amount"]
        elif account.account_type == AccountType.LIABILITY:
            liability_lines.append(line)
            total_liabilities += balance["amount"]
        elif account.account_type == AccountType.EQUITY:
            equity_lines.append(line)
            total_equity += balance["amount"]
    
    # Add current year earnings to equity
    pl = generate_profit_loss(tenant, branch, 
        period_start=date(as_of_date.year, 1, 1), 
        period_end=as_of_date)
    if pl["net_profit"] != 0:
        equity_lines.append({
            "account_code": "3999",
            "account_name": "Current Year Earnings",
            "amount": pl["net_profit"],
            "side": "CREDIT" if pl["net_profit"] >= 0 else "DEBIT",
        })
        total_equity += pl["net_profit"]
    
    total_liabilities_equity = total_liabilities + total_equity
    
    return {
        "as_of_date": as_of_date,
        "branch": branch,
        "asset_lines": asset_lines,
        "liability_lines": liability_lines,
        "equity_lines": equity_lines,
        "total_assets": total_assets,
        "total_liabilities": total_liabilities,
        "total_equity": total_equity,
        "total_liabilities_equity": total_liabilities_equity,
        "is_balanced": abs(total_assets - total_liabilities_equity) < Decimal("0.01"),
        "difference": total_assets - total_liabilities_equity,
    }


def generate_cash_flow(tenant, branch=None, period_start=None, period_end=None):
    """
    Generate Cash Flow Statement (Indirect Method).
    """
    if period_start is None:
        period_start = date.today().replace(day=1)
    if period_end is None:
        period_end = date.today()
    
    # This is a simplified version - full implementation would track
    # changes in working capital accounts
    
    pl = generate_profit_loss(tenant, branch, period_start, period_end)
    
    # Operating activities
    net_profit = pl["net_profit"]
    
    # Adjustments for non-cash items (depreciation, etc.)
    depreciation_accounts = Account.objects.filter(
        tenant=tenant,
        is_active=True,
        sub_type=AccountSubType.DEPRECIATION
    )
    if branch:
        depreciation_accounts = depreciation_accounts.filter(branch=branch)
    
    depreciation = Decimal("0")
    for account in depreciation_accounts:
        balance = get_account_balance_for_period(account, period_start, period_end)
        depreciation += balance["net_movement"]
    
    # Changes in working capital (simplified)
    # In a full implementation, this would track AR, AP, Inventory changes
    
    operating_cash_flow = net_profit + depreciation
    
    # Investing activities (asset purchases/sales)
    investing_cash_flow = Decimal("0")
    
    # Financing activities (loans, equity)
    financing_cash_flow = Decimal("0")
    
    net_cash_flow = operating_cash_flow + investing_cash_flow + financing_cash_flow
    
    # Beginning cash
    cash_accounts = Account.objects.filter(
        tenant=tenant,
        is_active=True,
        account_type=AccountType.ASSET,
        sub_type=AccountSubType.CURRENT_ASSET,
        code__startswith="10"  # Typically cash accounts start with 10
    )
    if branch:
        cash_accounts = cash_accounts.filter(branch=branch)
    
    beginning_cash = Decimal("0")
    for account in cash_accounts:
        balance = get_account_balance(account, period_start - timedelta(days=1))
        beginning_cash += balance["amount"]
    
    ending_cash = beginning_cash + net_cash_flow
    
    return {
        "period_start": period_start,
        "period_end": period_end,
        "branch": branch,
        "operating_activities": {
            "net_profit": net_profit,
            "depreciation": depreciation,
            "operating_cash_flow": operating_cash_flow,
        },
        "investing_activities": {
            "cash_flow": investing_cash_flow,
        },
        "financing_activities": {
            "cash_flow": financing_cash_flow,
        },
        "net_cash_flow": net_cash_flow,
        "beginning_cash": beginning_cash,
        "ending_cash": ending_cash,
    }


def create_journal_entry(tenant, branch, date, description, reference, lines, source=JournalEntry.Source.MANUAL, created_by=None):
    """
    Create a new journal entry with lines.
    
    Args:
        tenant: Tenant instance
        branch: Branch instance or None
        date: Entry date
        description: Entry description
        reference: External reference
        lines: List of dicts with keys: account, debit, credit, description, cost_center, project, department
        source: JournalEntry.Source
        created_by: User instance
    
    Returns:
        JournalEntry instance (unposted draft)
    """
    # Validate lines
    total_debit = Decimal("0")
    total_credit = Decimal("0")
    
    for line in lines:
        if (line.get("debit", 0) > 0 and line.get("credit", 0) > 0) or \
           (line.get("debit", 0) == 0 and line.get("credit", 0) == 0):
            raise ValueError("Each line must have either debit or credit, not both or neither.")
        total_debit += Decimal(str(line.get("debit", 0)))
        total_credit += Decimal(str(line.get("credit", 0)))
    
    if total_debit != total_credit:
        raise ValueError(f"Entry not balanced: Debits {total_debit} != Credits {total_credit}")
    
    # Generate entry number
    period = date.strftime("%Y-%m")
    last_entry = JournalEntry.objects.filter(
        tenant=tenant,
        branch=branch,
        period=period
    ).order_by("-entry_number").first()
    
    if last_entry and last_entry.entry_number:
        try:
            last_num = int(last_entry.entry_number.split("-")[-1])
            next_num = last_num + 1
        except (ValueError, IndexError):
            next_num = 1
    else:
        next_num = 1
    
    entry_number = f"JE-{period}-{next_num:04d}"
    
    with transaction.atomic():
        entry = JournalEntry.objects.create(
            tenant=tenant,
            branch=branch,
            entry_number=entry_number,
            date=date,
            reference=reference,
            description=description,
            source=source,
            status=JournalEntry.Status.DRAFT,
            created_by=created_by,
            period=period,
            fiscal_year=date.year,
            total_debit=total_debit,
            total_credit=total_credit,
        )
        
        for i, line in enumerate(lines, 1):
            JournalEntryLine.objects.create(
                tenant=tenant,
                journal_entry=entry,
                account=line["account"],
                line_number=i,
                description=line.get("description", ""),
                debit=Decimal(str(line.get("debit", 0))),
                credit=Decimal(str(line.get("credit", 0))),
                cost_center=line.get("cost_center", ""),
                project=line.get("project", ""),
                department=line.get("department", ""),
            )
    
    return entry