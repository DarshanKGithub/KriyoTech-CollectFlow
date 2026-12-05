from django.urls import path

from .views import (
    FASTagTransactionActionView,
    FASTagTransactionView,
    FuelAnalyticsView,
    FuelBudgetDetail,
    FuelBudgetView,
    FuelCardTransactionActionView,
    FuelCardTransactionView,
    FuelIndentActionView,
    FuelIndentRequestDetail,
    FuelIndentRequestView,
    FuelWalletDetail,
    FuelWalletTransactionView,
    FuelWalletView,
    TollTransactionActionView,
    TollTransactionView,
)

urlpatterns = [
    # Toll Transactions
    path('toll-transactions', TollTransactionView.as_view(), name='toll-transactions'),
    path(
        'toll-transactions/<uuid:transaction_id>/<str:action>',
        TollTransactionActionView.as_view(),
        name='toll-transaction-action',
    ),
    # Fuel Budgets
    path('budgets', FuelBudgetView.as_view(), name='fuel-budgets'),
    path('budgets/<uuid:vehicle_id>', FuelBudgetDetail.as_view(), name='fuel-budget-detail'),
    # Fuel Indents
    path('indents', FuelIndentRequestView.as_view(), name='fuel-indents'),
    path('indents/<uuid:indent_id>', FuelIndentRequestDetail.as_view(), name='fuel-indent-detail'),
    path('indents/<uuid:indent_id>/<str:action>', FuelIndentActionView.as_view(), name='fuel-indent-action'),
    # Fuel Wallets
    path('wallets', FuelWalletView.as_view(), name='fuel-wallets'),
    path('wallets/<uuid:wallet_id>', FuelWalletDetail.as_view(), name='fuel-wallet-detail'),
    path('wallet-transactions', FuelWalletTransactionView.as_view(), name='fuel-wallet-transactions'),
    # Fuel Card Transactions
    path('card-transactions', FuelCardTransactionView.as_view(), name='fuel-card-transactions'),
    path(
        'card-transactions/<uuid:transaction_id>/<str:action>',
        FuelCardTransactionActionView.as_view(),
        name='fuel-card-transaction-action',
    ),
    # FASTag Transactions
    path('fastag-transactions', FASTagTransactionView.as_view(), name='fastag-transactions'),
    path(
        'fastag-transactions/<uuid:transaction_id>/<str:action>',
        FASTagTransactionActionView.as_view(),
        name='fastag-transaction-action',
    ),
    # Analytics
    path('analytics', FuelAnalyticsView.as_view(), name='fuel-analytics'),
]
