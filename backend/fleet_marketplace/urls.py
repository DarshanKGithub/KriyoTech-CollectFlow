from django.urls import path

from .views import (
    FreightLoadActionView,
    FreightLoadCollection,
    FreightLoadDetail,
    LoadBidActionView,
    LoadBidView,
    LoadContractActionView,
    LoadContractDetail,
    LoadContractView,
    LoadPaymentActionView,
    LoadPaymentView,
    LoadReviewView,
    MarketplaceDashboardView,
    MarketplaceDisputeActionView,
    MarketplaceDisputeView,
    ShipperCollection,
    ShipperDetail,
    ShipperVerifyView,
    TransporterCollection,
    TransporterDetail,
    TransporterVerifyView,
)

urlpatterns = [
    # Shippers
    path('shippers', ShipperCollection.as_view(), name='shippers'),
    path('shippers/<uuid:shipper_id>', ShipperDetail.as_view(), name='shipper-detail'),
    path('shippers/<uuid:shipper_id>/<str:action>', ShipperVerifyView.as_view(), name='shipper-action'),
    # Transporters
    path('transporters', TransporterCollection.as_view(), name='transporters'),
    path('transporters/<uuid:transporter_id>', TransporterDetail.as_view(), name='transporter-detail'),
    path('transporters/<uuid:transporter_id>/<str:action>', TransporterVerifyView.as_view(), name='transporter-action'),
    # Freight Loads
    path('loads', FreightLoadCollection.as_view(), name='loads'),
    path('loads/<uuid:load_id>', FreightLoadDetail.as_view(), name='load-detail'),
    path('loads/<uuid:load_id>/<str:action>', FreightLoadActionView.as_view(), name='load-action'),
    # Load Bids
    path('loads/<uuid:load_id>/bids', LoadBidView.as_view(), name='load-bids'),
    path('loads/<uuid:load_id>/bids/<uuid:bid_id>/<str:action>', LoadBidActionView.as_view(), name='load-bid-action'),
    # Load Contracts
    path('contracts', LoadContractView.as_view(), name='contracts'),
    path('contracts/<uuid:contract_id>', LoadContractDetail.as_view(), name='contract-detail'),
    path('contracts/<uuid:contract_id>/<str:action>', LoadContractActionView.as_view(), name='contract-action'),
    # Load Payments
    path('payments', LoadPaymentView.as_view(), name='payments'),
    path('payments/<uuid:payment_id>/<str:action>', LoadPaymentActionView.as_view(), name='payment-action'),
    # Load Reviews
    path('loads/<uuid:load_id>/review', LoadReviewView.as_view(), name='load-review'),
    # Marketplace Disputes
    path('disputes', MarketplaceDisputeView.as_view(), name='disputes'),
    path('disputes/<uuid:dispute_id>/<str:action>', MarketplaceDisputeActionView.as_view(), name='dispute-action'),
    # Analytics
    path('analytics', MarketplaceDashboardView.as_view(), name='marketplace-analytics'),
]
