"""
Inventory URLs
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    StockItemViewSet,
    StockLocationViewSet,
    StockMovementViewSet,
    StockBalanceViewSet,
    StockTakeViewSet,
    StockTakeLineViewSet,
)

router = DefaultRouter()
router.register(r"items", StockItemViewSet, basename="inventory-item")
router.register(r"locations", StockLocationViewSet, basename="inventory-location")
router.register(r"movements", StockMovementViewSet, basename="inventory-movement")
router.register(r"balances", StockBalanceViewSet, basename="inventory-balance")
router.register(r"stock-takes", StockTakeViewSet, basename="inventory-stock-take")
router.register(r"stock-take-lines", StockTakeLineViewSet, basename="inventory-stock-take-line")

urlpatterns = [
    path("", include(router.urls)),
]