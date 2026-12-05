from django.urls import path

from .views import (
    ClaimDocumentView,
    ClaimSettlementActionView,
    ClaimSettlementView,
    InsuranceAnalyticsView,
    InsuranceBrokerDetail,
    InsuranceBrokerView,
    InsuranceClaimActionView,
    InsuranceClaimCollection,
    InsuranceClaimDetail,
    InsurancePolicyActionView,
    InsurancePolicyCollection,
    InsurancePolicyDetail,
    InsuranceRenewalActionView,
    InsuranceRenewalView,
    PremiumPaymentActionView,
    PremiumPaymentView,
)

urlpatterns = [
    # Insurance Policies
    path('policies', InsurancePolicyCollection.as_view(), name='insurance-policies'),
    path('policies/<uuid:policy_id>', InsurancePolicyDetail.as_view(), name='insurance-policy-detail'),
    path('policies/<uuid:policy_id>/<str:action>', InsurancePolicyActionView.as_view(), name='insurance-policy-action'),
    # Claims
    path('claims', InsuranceClaimCollection.as_view(), name='insurance-claims'),
    path('claims/<uuid:claim_id>', InsuranceClaimDetail.as_view(), name='insurance-claim-detail'),
    path('claims/<uuid:claim_id>/<str:action>', InsuranceClaimActionView.as_view(), name='insurance-claim-action'),
    path('claims/<uuid:claim_id>/documents', ClaimDocumentView.as_view(), name='claim-documents'),
    # Claim Settlements
    path('settlements', ClaimSettlementView.as_view(), name='claim-settlements'),
    path(
        'settlements/<uuid:settlement_id>/<str:action>',
        ClaimSettlementActionView.as_view(),
        name='claim-settlement-action',
    ),
    # Premium Payments
    path('premium-payments', PremiumPaymentView.as_view(), name='premium-payments'),
    path(
        'premium-payments/<uuid:payment_id>/<str:action>',
        PremiumPaymentActionView.as_view(),
        name='premium-payment-action',
    ),
    # Renewals
    path('renewals', InsuranceRenewalView.as_view(), name='insurance-renewals'),
    path(
        'renewals/<uuid:renewal_id>/<str:action>', InsuranceRenewalActionView.as_view(), name='insurance-renewal-action'
    ),
    # Brokers
    path('brokers', InsuranceBrokerView.as_view(), name='insurance-brokers'),
    path('brokers/<uuid:broker_id>', InsuranceBrokerDetail.as_view(), name='insurance-broker-detail'),
    # Analytics
    path('analytics', InsuranceAnalyticsView.as_view(), name='insurance-analytics'),
]
