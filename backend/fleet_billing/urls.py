from django.urls import path

from .views import (
    BillingAnalyticsView,
    CustomerBillingContractView,
    CustomerServiceRateView,
    LorryReceiptActionView,
    LorryReceiptCollection,
    LorryReceiptDetail,
    LorryReceiptTemplateView,
    TransportCollectionView,
    TransportCreditNoteView,
    TransportInvoiceActionView,
    TransportInvoiceDetail,
    TransportInvoiceView,
    TransportOrderCollection,
    TransportOrderDetail,
    TripBillableServiceView,
    TripCostCenterView,
    TripDeliveryProofView,
    TripExpenseLineView,
    TripProfitabilityActionView,
    TripProfitabilityView,
    TripRevenueLineView,
)

urlpatterns = [
    # Transport Orders
    path('transport-orders', TransportOrderCollection.as_view(), name='transport-orders'),
    path('transport-orders/<uuid:order_id>', TransportOrderDetail.as_view(), name='transport-order-detail'),
    # Lorry Receipts
    path('lorry-receipts', LorryReceiptCollection.as_view(), name='lorry-receipts'),
    path('lorry-receipts/<uuid:lr_id>', LorryReceiptDetail.as_view(), name='lorry-receipt-detail'),
    path('lorry-receipts/<uuid:lr_id>/<str:action>', LorryReceiptActionView.as_view(), name='lorry-receipt-action'),
    # Lorry Receipt Templates
    path('lorry-receipt-templates', LorryReceiptTemplateView.as_view(), name='lorry-receipt-templates'),
    # Trip Revenue & Expense Lines
    path('trips/<uuid:trip_id>/revenue-lines', TripRevenueLineView.as_view(), name='trip-revenue-lines'),
    path('trips/<uuid:trip_id>/expense-lines', TripExpenseLineView.as_view(), name='trip-expense-lines'),
    # Trip Profitability
    path('trips/<uuid:trip_id>/profitability', TripProfitabilityView.as_view(), name='trip-profitability'),
    path(
        'trips/<uuid:trip_id>/profitability/<str:action>',
        TripProfitabilityActionView.as_view(),
        name='trip-profitability-action',
    ),
    path('cost-centers', TripCostCenterView.as_view(), name='cost-centers'),
    # Customer Billing Contracts
    path('billing-contracts', CustomerBillingContractView.as_view(), name='billing-contracts'),
    path('service-rates', CustomerServiceRateView.as_view(), name='service-rates'),
    # Trip Billable Services
    path('trips/<uuid:trip_id>/billable-services', TripBillableServiceView.as_view(), name='trip-billable-services'),
    # Transport Invoices
    path('invoices', TransportInvoiceView.as_view(), name='invoices'),
    path('invoices/<uuid:invoice_id>', TransportInvoiceDetail.as_view(), name='invoice-detail'),
    path('invoices/<uuid:invoice_id>/<str:action>', TransportInvoiceActionView.as_view(), name='invoice-action'),
    # Transport Collections
    path('collections', TransportCollectionView.as_view(), name='collections'),
    # Transport Credit Notes
    path('credit-notes', TransportCreditNoteView.as_view(), name='credit-notes'),
    # Trip Delivery Proof
    path('delivery-proofs', TripDeliveryProofView.as_view(), name='delivery-proofs'),
    # Analytics
    path('analytics', BillingAnalyticsView.as_view(), name='billing-analytics'),
]
