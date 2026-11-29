from django.apps import AppConfig


class BudgetsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.finance.budgets'
    label = 'finance_budgets'
    verbose_name = 'Finance Budgets'
