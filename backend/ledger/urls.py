"""
General Ledger URLs
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AccountBalanceViewSet,
    AccountViewSet,
    FiscalPeriodViewSet,
    JournalEntryLineViewSet,
    JournalEntryViewSet,
)

router = DefaultRouter()
router.register(r'accounts', AccountViewSet, basename='ledger-account')
router.register(r'journal-entries', JournalEntryViewSet, basename='ledger-journal-entry')
router.register(r'journal-lines', JournalEntryLineViewSet, basename='ledger-journal-line')
router.register(r'balances', AccountBalanceViewSet, basename='ledger-balance')
router.register(r'fiscal-periods', FiscalPeriodViewSet, basename='ledger-fiscal-period')

urlpatterns = [
    path('', include(router.urls)),
]
