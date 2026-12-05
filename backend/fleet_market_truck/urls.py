from django.urls import path

from .views import (
    MarketTruckActionView,
    MarketTruckAdvanceActionView,
    MarketTruckAdvanceView,
    MarketTruckAnalyticsView,
    MarketTruckCollection,
    MarketTruckDeductionRuleDetail,
    MarketTruckDeductionRuleView,
    MarketTruckDetail,
    MarketTruckOwnerCollection,
    MarketTruckOwnerDetail,
    MarketTruckOwnerVerifyView,
    MarketTruckPaymentActionView,
    MarketTruckPaymentView,
    MarketTruckTripSettlementActionView,
    MarketTruckTripSettlementDetail,
    MarketTruckTripSettlementView,
)

urlpatterns = [
    # Market Truck Owners
    path('owners', MarketTruckOwnerCollection.as_view(), name='market-truck-owners'),
    path('owners/<uuid:owner_id>', MarketTruckOwnerDetail.as_view(), name='market-truck-owner-detail'),
    path('owners/<uuid:owner_id>/<str:action>', MarketTruckOwnerVerifyView.as_view(), name='market-truck-owner-action'),
    # Market Trucks
    path('trucks', MarketTruckCollection.as_view(), name='market-trucks'),
    path('trucks/<uuid:truck_id>', MarketTruckDetail.as_view(), name='market-truck-detail'),
    path('trucks/<uuid:truck_id>/<str:action>', MarketTruckActionView.as_view(), name='market-truck-action'),
    # Market Truck Advances
    path('advances', MarketTruckAdvanceView.as_view(), name='market-truck-advances'),
    path(
        'advances/<uuid:advance_id>/<str:action>',
        MarketTruckAdvanceActionView.as_view(),
        name='market-truck-advance-action',
    ),
    # Trip Settlements
    path('settlements', MarketTruckTripSettlementView.as_view(), name='market-truck-settlements'),
    path(
        'settlements/<uuid:settlement_id>',
        MarketTruckTripSettlementDetail.as_view(),
        name='market-truck-settlement-detail',
    ),
    path(
        'settlements/<uuid:settlement_id>/<str:action>',
        MarketTruckTripSettlementActionView.as_view(),
        name='market-truck-settlement-action',
    ),
    # Payments
    path('payments', MarketTruckPaymentView.as_view(), name='market-truck-payments'),
    path(
        'payments/<uuid:payment_id>/<str:action>',
        MarketTruckPaymentActionView.as_view(),
        name='market-truck-payment-action',
    ),
    # Deduction Rules
    path('deduction-rules', MarketTruckDeductionRuleView.as_view(), name='market-truck-deduction-rules'),
    path(
        'deduction-rules/<uuid:rule_id>',
        MarketTruckDeductionRuleDetail.as_view(),
        name='market-truck-deduction-rule-detail',
    ),
    # Analytics
    path('analytics', MarketTruckAnalyticsView.as_view(), name='market-truck-analytics'),
]
