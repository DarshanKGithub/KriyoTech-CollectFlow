from django.urls import path
from .exceptions import FleetExceptions, FleetExceptionDetail
from .routing import RouteEtaHistory, RouteIntegration
from .shipment_portal import ShipmentLinks, PublicShipment
from .enhanced_shipment_portal import PublicShipmentV2, PublicShipmentKML
from .customer_notifications import CustomerNotificationStatus, WhatsAppDeliveryWebhook
from .operations import DockDetentionAction, FuelManagement, MaintenanceReliability, MaintenanceReturnToService, ReturnLoadHistory, ReturnLoadCancel
from .geofence_views import FleetGeofenceDetail, FleetGeofenceEvents, FleetGeofences
from .gps_providers import FleetGpsDeviceDetail, FleetGpsDevices, FleetGpsProviderIntake
from .traccar import FleetTraccarPositions
from .dispatch import FleetDispatchRecommendations
from .dispatch_planning import FleetDispatchPlanOptimize, FleetDispatchPlanConfirm, FleetDriverSchedules, FleetDriverScheduleDetail, FleetTripStopAction
from .lrs import LorryReceiptCancel, LorryReceipts, LorryReceiptPdfDownload, LorryReceiptGenerateEWayBill
from .pod import (
    TripPodDownload, TripPodVerification,
    TripPodLinkGenerate, PublicTripPodUpload,
    TripPodOTPSend, TripPodOTPVerify
)
from .ar_automation import BillingReadiness, Contracts, ContractRates, RetryOrderDraft, TripServices
from .closeout import ReadyToBill, CloseoutCorrection, PrepareTripDrafts
from .fuel_explanations import FuelCostExplanations
from .maintenance_work_orders import MaintenanceWorkOrders, MaintenanceWorkOrderAction, ScanMaintenanceReminders
from .compliance_views import EWayBillMonitorView, EinvoiceStatusView, GSTR2BMatchView, VehicleComplianceView, DriverComplianceView
from .fleet_management_views import (
    # Tyre
    TyreBrandListCreate, TyreBrandDetail, TyreModelListCreate, TyreModelDetail,
    TyreListCreate, TyreDetail, TyreAssignVehicle, TyreRotationListCreate,
    TyreRetreadListCreate, TyreRotationScheduleListCreate, TyreAnalyticsView,
    # Workshop
    PartCategoryListCreate, SparePartListCreate, SparePartDetail,
    WorkshopListCreate, WorkshopStockView, StockMovementListCreate,
    StockAlertListView, InventoryExportView,
    # Incidents
    IncidentListCreate, IncidentDetail, IncidentAttachmentUpload,
    IncidentTimelineView, RoadsideAssistanceVendorListCreate, NearbyRoadsideVendorsView,
    # Driver Scorecard
    DriverSafetyEventListCreate, DriverScoreCardListView, DriverScoreCardCalculateView,
    DriverBonusListCreate, DriverBonusApproveView, DriverAnalyticsView,
)

from .whatsapp_views import WhatsAppWebhookView, WhatsAppTemplateView, whatsapp_webhook

from .ai_services import RouteCostEstimateView, FuelAnomalyDetectionView, OperationsCopilotView, DispatchCopilotView, CollectionsAgentView, DocumentExtractorView, ExceptionResolverView, MaintenanceAdvisorView, FreightNegotiationAssistantView
from .assistant_chat import AssistantChat
from .money_saved_dashboard import MoneySavedDashboard
from .customer_scorecard import (
    CustomerScoreCardListCreate, CustomerScoreCardDetail,
    CustomerScoreCardBulkCalculate
)
from .self_service_billing import (
    PublicBillingPortal, CustomerBillingPortal, CustomerStatementView,
    CustomerDisputeView
)
from .embedded_tracking import EmbeddedTrackingView
from .ais140 import (
    AIS140DeviceListCreate, AIS140DeviceDetail, AIS140DeviceHeartbeat,
    AIS140AlertListCreate, AIS140AlertDetail,
    AIS140CertificateListCreate, AIS140CertificateDetail,
    AIS140ComplianceReportListCreate, AIS140ComplianceReportDetail,
    AIS140Dashboard
)
from .tds_automation import (
    TDSConfigView,
    VendorTDSProfileListCreate, VendorTDSProfileDetail,
    TDSDeductionListCreate, TDSDeductionDetail,
    TDSReturnListCreate, TDSReturnDetail,
    TDSReconciliationListCreate, TDSReconciliationMatch,
    TDSDashboard
)
from .gst_reconciliation import (
    GSTReconciliationConfigView,
    GSTInvoiceListCreate, GSTInvoiceDetail,
    GSTEwayBillListCreate, GSTEwayBillDetail,
    GSTReconciliationListCreate, GSTReconciliationAutoMatch, GSTReconciliationDetail,
    GSTComplianceReportListCreate, GSTComplianceReportGenerate,
    GSTVendorScoreList, GSTVendorScoreDetail,
    GSTDashboard
)
from .profitability import (
    TripProfitabilityDetail, TripProfitabilityList, TripProfitabilityAggregate,
    TripCostCenterList, TripProfitabilityFinalize
)
from .detention import (
    DetentionRuleListCreate, DetentionRuleDetail,
    DetentionClaimListCreate, DetentionClaimDetail,
    DetentionDebitNoteList, DockAppointmentDetention
)
from .fuel_indent import (
    FuelIndentRequestListCreate, FuelIndentRequestDetail,
    FuelWalletListCreate, FuelWalletDetail,
    FuelWalletTransactionList,
    FuelCardTransactionList, FuelCardTransactionMatch,
    FuelCardTransactionImport
)
from .market_truck import (
    MarketTruckOwnerListCreate, MarketTruckOwnerDetail, MarketTruckOwnerVerify,
    MarketTruckListCreate, MarketTruckDetail,
    MarketTruckAdvanceListCreate, MarketTruckAdvanceDetail,
    MarketTruckSettlementListCreate, MarketTruckSettlementDetail,
    MarketTruckPaymentList,
    MarketTruckDeductionRuleListCreate, MarketTruckDeductionRuleDetail,
    MarketTruckDashboard, MarketTruckOwnerPerformance
)
from .ev_fleet import (
    EVChargingStationListCreate, EVChargingStationDetail,
    EVChargingSessionListCreate, EVChargingSessionDetail,
    EVBatteryHealthLogListCreate, EVBatteryHealthLogDetail,
    EVChargingCostListCreate,
    EVRoutePlanListCreate, EVRoutePlanDetail,
    EVRangeEstimateListCreate, EVRangeEstimateDetail,
    EVFleetDashboard
)
from .carbon_analytics import CarbonAnalyticsView, GreenRoutingView
from .dynamic_pricing import DynamicPricingView, LanePricingAnalyticsView, PricingSimulationView
from .demand_forecasting import DemandForecastView, CapacityPlanningView, SeasonalDemandView
from .load_marketplace import (
    ShipperListCreate, ShipperDetail,
    TransporterListCreate, TransporterDetail,
    FreightLoadListCreate, FreightLoadDetail,
    LoadBidListCreate, LoadBidDetail,
    LoadContractListCreate,
    LoadPaymentListCreate, LoadPaymentRelease,
    LoadReviewCreate,
    MarketplaceDisputeListCreate, MarketplaceDisputeDetail,
    MarketplaceDashboard
)
from .predictive_maintenance import (
    MaintenancePredictionListCreate, MaintenancePredictionDetail,
    VehicleHealthScoreList, VehicleHealthScoreDetail,
    MaintenanceSensorReadingListCreate,
    MaintenanceRuleListCreate, MaintenanceRuleDetail,
    MaintenanceAlertListCreate, MaintenanceAlertDetail,
    MaintenanceWorkOrderTemplateListCreate, MaintenanceWorkOrderTemplateDetail,
    PredictiveMaintenanceDashboard
)
from .cold_chain import (
    ColdChainDeviceListCreate, ColdChainDeviceDetail, ColdChainDeviceCalibrate,
    ColdChainShipmentListCreate, ColdChainShipmentDetail,
    ColdChainTemperatureReadingIngest, ColdChainTemperatureReadingList,
    ColdChainExcursionListCreate, ColdChainExcursionDetail,
    ColdChainComplianceReportListCreate, ColdChainComplianceReportDetail,
    ColdChainDashboard
)
from .insurance import (
    InsurancePolicyListCreate, InsurancePolicyDetail,
    InsuranceClaimListCreate, InsuranceClaimDetail,
    ClaimDocumentListCreate,
    ClaimSettlementListCreate, ClaimSettlementRelease,
    InsurancePremiumPaymentListCreate, InsurancePremiumPaymentPay,
    InsuranceRenewalListCreate, InsuranceRenewalDetail,
    InsuranceBrokerListCreate,
    InsuranceDashboard
)
from .document_lifecycle import (
    VehicleDocumentReminderListCreate, VehicleDocumentReminderDetail,
    VehicleDocumentRenewalListCreate, VehicleDocumentRenewalDetail,
    VehicleDocumentComplianceList, VehicleDocumentComplianceDetail,
    DocumentLifecycleDashboard
)

from .views import DockAppointmentAction, DockAppointments, DriverAdvances, DriverAdvanceRecoveries, DriverLedgerExport, DriverPayPolicies, DriverPayPolicyDetail, DriverSalaryAdjustments, DriverSalaryAdjustmentReview, DriverSalaries, DriverSalaryDetail, DriverSalaryPayments, DriverSalaryReview, DriverTripEarnings, DriverTripLocation, FleetAlerts, FleetCustomers, FleetCustomerDetail, FleetDashboard, FleetDirectory, FleetDirectoryDetail, FleetDocumentUpload, FleetDocks, FleetFollowUps, FleetLiveLocations, FleetTripLocationHistory, FleetLogisticsDocuments, FleetMaintenance, FleetOperationalReports, FleetRevenueLeakage, FleetVehicleDocumentDownload, FleetVehicleDocuments, FreightImportRowAction, FreightImports, FleetReminderSettings, FleetTripReport, MyDriverTrips, ReturnLoadOfferAction, ReturnLoadSuggestions, TransportCollectionAccounts, TransportInvoices, TransportInvoiceIssue, TransportInvoiceCollections, TransportInvoicePdfDownload, TransportInvoiceCreditNotes, FleetFastagTransactions, FleetFastagStatementImport, FleetFuelStatementImport, TransportOrders, TripAction, TripCollection, TripDetail, TripLines

urlpatterns = [
    path("maintenance/work-orders", MaintenanceWorkOrders.as_view()),
    path("maintenance/work-orders/scan", ScanMaintenanceReminders.as_view()),
    path("maintenance/work-orders/<uuid:order_id>/<str:action>", MaintenanceWorkOrderAction.as_view()),
    path("ready-to-bill", ReadyToBill.as_view()),
    path("ready-to-bill/<uuid:trip_id>/prepare", PrepareTripDrafts.as_view()),
    path("ready-to-bill/<uuid:trip_id>/correction", CloseoutCorrection.as_view()),
    path("ar/contracts", Contracts.as_view()),
    path("ar/billing-readiness", BillingReadiness.as_view()),
    path("ar/contracts/<int:contract_id>/rates", ContractRates.as_view()),
    path("ar/trips/<uuid:trip_id>/services", TripServices.as_view()),
    path("ar/orders/<uuid:order_id>/draft", RetryOrderDraft.as_view()),
    path("public/whatsapp-status", WhatsAppDeliveryWebhook.as_view()),
    path("customer-notifications", CustomerNotificationStatus.as_view()),
    path("route-integration", RouteIntegration.as_view()),
    path("dispatch-recommendations", FleetDispatchRecommendations.as_view()),
    path("dispatch-plans/optimize", FleetDispatchPlanOptimize.as_view()),
    path("dispatch-plans/<uuid:plan_id>/confirm", FleetDispatchPlanConfirm.as_view()),
    path("driver-schedules", FleetDriverSchedules.as_view()),
    path("driver-schedules/<uuid:schedule_id>", FleetDriverScheduleDetail.as_view()),
    path("trips/<uuid:trip_id>/stops/<uuid:stop_id>/<str:action>", FleetTripStopAction.as_view()),
    path("gps-devices", FleetGpsDevices.as_view()),
    path("gps-devices/<uuid:device_id>", FleetGpsDeviceDetail.as_view()),
    path("gps-provider/events", FleetGpsProviderIntake.as_view()),
    path("gps-provider/traccar/positions", FleetTraccarPositions.as_view()),
    path("trips/<uuid:trip_id>/refresh-route", RouteIntegration.as_view()),
    path("trips/<uuid:trip_id>/eta-history", RouteEtaHistory.as_view()),
    path("shipment-links", ShipmentLinks.as_view()),
    path("public/shipment/<str:token>", PublicShipment.as_view()),
    path("public/shipment/<str:token>/<str:download>", PublicShipment.as_view()),
    # Enhanced Shipment Portal v2
    path("public/shipment/v2/<str:token>", PublicShipmentV2.as_view()),
    path("public/shipment/v2/<str:token>/<str:download>", PublicShipmentV2.as_view()),
    path("public/shipment/<str:token>/route.kml", PublicShipmentKML.as_view()),
    path("reliability", MaintenanceReliability.as_view()),
    path("fuel", FuelManagement.as_view()),
    path("fuel/explanations", FuelCostExplanations.as_view()),
    path("maintenance/<uuid:record_id>/return-to-service", MaintenanceReturnToService.as_view()),
    path("detention/<uuid:appointment_id>/<str:action>", DockDetentionAction.as_view()),
    path("booking-history", ReturnLoadHistory.as_view()),
    path("booking-history/<uuid:offer_id>/cancel", ReturnLoadCancel.as_view()),
    path("exceptions", FleetExceptions.as_view()),
    path("exceptions/<uuid:case_id>", FleetExceptionDetail.as_view()),
    path("dashboard", FleetDashboard.as_view()),
    path("alerts", FleetAlerts.as_view()),
    path("reminder-settings", FleetReminderSettings.as_view()),
    path("operational-reports/<str:report_name>", FleetOperationalReports.as_view()),
    path("documents", FleetDocumentUpload.as_view()),
    path("vehicle-documents", FleetVehicleDocuments.as_view()),
    path("vehicle-documents/<uuid:record_id>/download", FleetVehicleDocumentDownload.as_view()),
    path("maintenance", FleetMaintenance.as_view()),
    path("logistics-documents", FleetLogisticsDocuments.as_view()),
    path("logistics-documents/<uuid:record_id>/review", FleetLogisticsDocuments.as_view()),
    path("freight-imports", FreightImports.as_view()),
    path("freight-import-rows/<uuid:row_id>/<str:action>", FreightImportRowAction.as_view()),
    path("customers", FleetCustomers.as_view()),
    path("customers/<uuid:customer_id>", FleetCustomerDetail.as_view()),
    path("orders", TransportOrders.as_view()),
    path("return-loads", ReturnLoadSuggestions.as_view()),
    path("return-loads/<uuid:source_trip_id>/<uuid:order_id>/<str:action>", ReturnLoadOfferAction.as_view()),
    path("docks", FleetDocks.as_view()),
    path("dock-appointments", DockAppointments.as_view()),
    path("dock-appointments/<uuid:appointment_id>/<str:action>", DockAppointmentAction.as_view()),
    path("customer-invoices", TransportInvoices.as_view()),
    path("customer-invoices/collection-accounts", TransportCollectionAccounts.as_view()),
    path("lorry-receipts", LorryReceipts.as_view()),
    path("lorry-receipts/<uuid:receipt_id>/cancel", LorryReceiptCancel.as_view()),
    path("lorry-receipts/<uuid:receipt_id>/pdf", LorryReceiptPdfDownload.as_view()),
    path("lorry-receipts/<uuid:receipt_id>/generate-eway-bill", LorryReceiptGenerateEWayBill.as_view()),
    path("revenue-leakage", FleetRevenueLeakage.as_view()),
    path("customer-invoices/<uuid:invoice_id>/issue", TransportInvoiceIssue.as_view()),
    path("customer-invoices/<uuid:invoice_id>/collections", TransportInvoiceCollections.as_view()),
    path("customer-invoices/<uuid:invoice_id>/pdf", TransportInvoicePdfDownload.as_view()),
    path("customer-invoices/<uuid:invoice_id>/credit-notes", TransportInvoiceCreditNotes.as_view()),
    path("fastag/transactions", FleetFastagTransactions.as_view()),
    path("fastag/sync", FleetFastagTransactions.as_view()),
    path("fastag/import-statement", FleetFastagStatementImport.as_view()),
    path("fuel/import-statement", FleetFuelStatementImport.as_view()),
    path("trips", TripCollection.as_view()),
    path("my-trips", MyDriverTrips.as_view()),
    path("trips/report", FleetTripReport.as_view()),
    path("live-locations", FleetLiveLocations.as_view()),
    path("trips/<uuid:trip_id>", TripDetail.as_view()),
    path("trips/<uuid:trip_id>/pod", TripPodDownload.as_view()),
    path("trips/<uuid:trip_id>/pod/verify", TripPodVerification.as_view()),
    path("trips/<uuid:trip_id>/pod/link", TripPodLinkGenerate.as_view()),
    path("trips/<uuid:trip_id>/pod/otp/send", TripPodOTPSend.as_view()),
    path("trips/<uuid:trip_id>/pod/otp/verify", TripPodOTPVerify.as_view()),
    path("public/pod/<str:token>", PublicTripPodUpload.as_view()),
    path("trips/<uuid:trip_id>/location", DriverTripLocation.as_view()),
    path("trips/<uuid:trip_id>/location-history", FleetTripLocationHistory.as_view()),
    path("geofences", FleetGeofences.as_view()),
    path("geofences/<uuid:geofence_id>", FleetGeofenceDetail.as_view()),
    path("geofence-events", FleetGeofenceEvents.as_view()),
    path("trips/<uuid:trip_id>/start", TripAction.as_view(), {"action": "start"}),
    path("trips/<uuid:trip_id>/load", TripAction.as_view(), {"action": "load"}),
    path("trips/<uuid:trip_id>/complete", TripAction.as_view(), {"action": "complete"}),
    path("trips/<uuid:trip_id>/submit", TripAction.as_view(), {"action": "submit"}),
    path("trips/<uuid:trip_id>/approve", TripAction.as_view(), {"action": "approve"}),
    path("trips/<uuid:trip_id>/reject", TripAction.as_view(), {"action": "reject"}),
    path("trips/<uuid:trip_id>/<str:kind>", TripLines.as_view()),
    path("trips/<uuid:trip_id>/<str:kind>/<uuid:line_id>", TripLines.as_view()),
    path("follow-ups", FleetFollowUps.as_view()),
    path("follow-ups/<uuid:followup_id>", FleetFollowUps.as_view()),
    path("driver-salaries", DriverSalaries.as_view()),
    path("driver-ledger.csv", DriverLedgerExport.as_view()),
    path("driver-advances", DriverAdvances.as_view()),
    path("driver-advances/<uuid:advance_id>/recoveries", DriverAdvanceRecoveries.as_view()),
    path("driver-pay-policies", DriverPayPolicies.as_view()),
    path("driver-pay-policies/<uuid:policy_id>", DriverPayPolicyDetail.as_view()),
    path("driver-earnings", DriverTripEarnings.as_view()),
    path("driver-salaries/<uuid:salary_id>/payments", DriverSalaryPayments.as_view()),
    path("driver-salaries/<uuid:salary_id>/adjustments", DriverSalaryAdjustments.as_view()),
    path("driver-salary-adjustments/<uuid:adjustment_id>/<str:action>", DriverSalaryAdjustmentReview.as_view()),
    path("driver-salaries/<uuid:salary_id>", DriverSalaryDetail.as_view()),
    path("driver-salaries/<uuid:salary_id>/<str:action>", DriverSalaryReview.as_view()),

    # Compliance Automation Endpoints
    path("compliance/eway-bills", EWayBillMonitorView.as_view()),
    path("compliance/einvoices", EinvoiceStatusView.as_view()),
    path("compliance/gstr2b", GSTR2BMatchView.as_view()),
    path("compliance/vehicles", VehicleComplianceView.as_view()),
    path("compliance/drivers", DriverComplianceView.as_view()),
    path("compliance/verify-vehicle", VehicleComplianceView.as_view()),
    path("compliance/verify-driver", DriverComplianceView.as_view()),

    # Tyre Lifecycle & Retreading
    path("tyre/brands", TyreBrandListCreate.as_view()),
    path("tyre/brands/<uuid:pk>", TyreBrandDetail.as_view()),
    path("tyre/models", TyreModelListCreate.as_view()),
    path("tyre/models/<uuid:pk>", TyreModelDetail.as_view()),
    path("tyres", TyreListCreate.as_view()),
    path("tyres/<uuid:pk>", TyreDetail.as_view()),
    path("tyres/<uuid:pk>/assign", TyreAssignVehicle.as_view()),
    path("tyre/rotations", TyreRotationListCreate.as_view()),
    path("tyre/retreads", TyreRetreadListCreate.as_view()),
    path("tyre/rotation-schedules", TyreRotationScheduleListCreate.as_view()),
    path("tyre/analytics", TyreAnalyticsView.as_view()),

    # Workshop & Inventory
    path("parts/categories", PartCategoryListCreate.as_view()),
    path("parts", SparePartListCreate.as_view()),
    path("parts/<uuid:pk>", SparePartDetail.as_view()),
    path("workshops", WorkshopListCreate.as_view()),
    path("inventory/stock", WorkshopStockView.as_view()),
    path("inventory/movements", StockMovementListCreate.as_view()),
    path("inventory/alerts", StockAlertListView.as_view()),
    path("inventory/alerts/<uuid:pk>", StockAlertListView.as_view()),
    path("inventory/export", InventoryExportView.as_view()),

    # Incidents & SOS
    path("incidents", IncidentListCreate.as_view()),
    path("incidents/<uuid:pk>", IncidentDetail.as_view()),
    path("incidents/<uuid:pk>/attachments", IncidentAttachmentUpload.as_view()),
    path("incidents/<uuid:pk>/timeline", IncidentTimelineView.as_view()),
    path("roadside-vendors", RoadsideAssistanceVendorListCreate.as_view()),
    path("roadside-vendors/nearby", NearbyRoadsideVendorsView.as_view()),

    # Driver Scorecard & Safety
    path("driver/safety-events", DriverSafetyEventListCreate.as_view()),
    path("driver/scorecards", DriverScoreCardListView.as_view()),
    path("driver/scorecards/calculate", DriverScoreCardCalculateView.as_view()),
    path("driver/bonuses", DriverBonusListCreate.as_view()),
    path("driver/bonuses/<uuid:pk>", DriverBonusApproveView.as_view()),
    path("driver/analytics", DriverAnalyticsView.as_view()),

    # WhatsApp Bot
    path("whatsapp/webhook", WhatsAppWebhookView.as_view()),
    path("whatsapp/webhook/fn", whatsapp_webhook),
    path("whatsapp/templates", WhatsAppTemplateView.as_view()),

    # AI Services
    path("ai/route-cost-estimate", RouteCostEstimateView.as_view()),
    path("ai/fuel-anomaly-detection", FuelAnomalyDetectionView.as_view()),
    path("ai/copilot", OperationsCopilotView.as_view()),
    path("ai/chat", AssistantChat.as_view()),
    path("ai/dispatch-copilot", DispatchCopilotView.as_view()),
    path("ai/collections-agent", CollectionsAgentView.as_view()),
    path("ai/document-extractor", DocumentExtractorView.as_view()),
    path("ai/exception-resolver", ExceptionResolverView.as_view()),
    path("ai/maintenance-advisor", MaintenanceAdvisorView.as_view()),
    path("ai/freight-negotiation", FreightNegotiationAssistantView.as_view()),

    # Customer Scorecard
    path("customer-scorecards", CustomerScoreCardListCreate.as_view()),
    path("customer-scorecards/<uuid:scorecard_id>", CustomerScoreCardDetail.as_view()),
    path("customer-scorecards/bulk-calculate", CustomerScoreCardBulkCalculate.as_view()),

    # Self-Service Billing
    path("billing/portal/<str:token>", PublicBillingPortal.as_view()),
    path("billing/portal/<str:token>/<str:download>", PublicBillingPortal.as_view()),
    path("billing/customer", CustomerBillingPortal.as_view()),
    path("billing/statements", CustomerStatementView.as_view()),
    path("billing/disputes", CustomerDisputeView.as_view()),

    # Embedded Tracking Link
    path("public/track/<str:token>", EmbeddedTrackingView.as_view()),
    path("public/track/<str:token>/embed", EmbeddedTrackingView.as_view()),

    # Money Saved Dashboard
    path("money-saved/dashboard", MoneySavedDashboard.as_view()),

    # EV Fleet Module
    path("ev/dashboard", EVFleetDashboard.as_view()),
    path("ev/stations", EVChargingStationListCreate.as_view()),
    path("ev/stations/<uuid:station_id>", EVChargingStationDetail.as_view()),
    path("ev/sessions", EVChargingSessionListCreate.as_view()),
    path("ev/sessions/<uuid:session_id>", EVChargingSessionDetail.as_view()),
    path("ev/battery-health", EVBatteryHealthLogListCreate.as_view()),
    path("ev/battery-health/<uuid:log_id>", EVBatteryHealthLogDetail.as_view()),
    path("ev/charging-costs", EVChargingCostListCreate.as_view()),
    path("ev/route-plans", EVRoutePlanListCreate.as_view()),
    path("ev/route-plans/<uuid:plan_id>", EVRoutePlanDetail.as_view()),
    path("ev/range-estimates", EVRangeEstimateListCreate.as_view()),
    path("ev/range-estimates/<uuid:estimate_id>", EVRangeEstimateDetail.as_view()),

    # Carbon & Sustainability Analytics
    path("carbon/analytics", CarbonAnalyticsView.as_view()),
    path("carbon/green-routing", GreenRoutingView.as_view()),

    # Dynamic Freight Pricing
    path("pricing/calculate", DynamicPricingView.as_view()),
    path("pricing/lane-analytics", LanePricingAnalyticsView.as_view()),
    path("pricing/simulate", PricingSimulationView.as_view()),

    # Demand Forecasting
    path("forecast/demand", DemandForecastView.as_view()),
    path("forecast/capacity", CapacityPlanningView.as_view()),
    path("forecast/seasonal", SeasonalDemandView.as_view()),

    # AIS-140 Compliance
    path("ais140/dashboard", AIS140Dashboard.as_view()),
    path("ais140/devices", AIS140DeviceListCreate.as_view()),
    path("ais140/devices/<uuid:device_id>", AIS140DeviceDetail.as_view()),
    path("ais140/devices/<uuid:device_id>/heartbeat", AIS140DeviceHeartbeat.as_view()),
    path("ais140/alerts", AIS140AlertListCreate.as_view()),
    path("ais140/alerts/<uuid:alert_id>", AIS140AlertDetail.as_view()),
    path("ais140/certificates", AIS140CertificateListCreate.as_view()),
    path("ais140/certificates/<uuid:cert_id>", AIS140CertificateDetail.as_view()),
    path("ais140/reports", AIS140ComplianceReportListCreate.as_view()),
    path("ais140/reports/<uuid:report_id>", AIS140ComplianceReportDetail.as_view()),
    path("ais140/dashboard", AIS140Dashboard.as_view()),

    # TDS Automation
    path("tds/config", TDSConfigView.as_view()),
    path("tds/vendor-profiles", VendorTDSProfileListCreate.as_view()),
    path("tds/vendor-profiles/<uuid:profile_id>", VendorTDSProfileDetail.as_view()),
    path("tds/deductions", TDSDeductionListCreate.as_view()),
    path("tds/deductions/<uuid:deduction_id>", TDSDeductionDetail.as_view()),
    path("tds/returns", TDSReturnListCreate.as_view()),
    path("tds/returns/<uuid:return_id>", TDSReturnDetail.as_view()),
    path("tds/reconciliation", TDSReconciliationListCreate.as_view()),
    path("tds/reconciliation/<uuid:reconciliation_id>/match", TDSReconciliationMatch.as_view()),
    path("tds/dashboard", TDSDashboard.as_view()),

    # GST Reconciliation
    path("gst/config", GSTReconciliationConfigView.as_view()),
    path("gst/invoices", GSTInvoiceListCreate.as_view()),
    path("gst/invoices/<uuid:invoice_id>", GSTInvoiceDetail.as_view()),
    path("gst/ewaybills", GSTEwayBillListCreate.as_view()),
    path("gst/ewaybills/<uuid:ewaybill_id>", GSTEwayBillDetail.as_view()),
    path("gst/reconciliation", GSTReconciliationListCreate.as_view()),
    path("gst/reconciliation/auto-match", GSTReconciliationAutoMatch.as_view()),
    path("gst/reconciliation/<uuid:reconciliation_id>", GSTReconciliationDetail.as_view()),
    path("gst/compliance-reports", GSTComplianceReportListCreate.as_view()),
    path("gst/compliance-reports/<uuid:report_id>/generate", GSTComplianceReportGenerate.as_view()),
    path("gst/vendor-scores", GSTVendorScoreList.as_view()),
    path("gst/vendor-scores/<uuid:vendor_id>", GSTVendorScoreDetail.as_view()),
    path("gst/dashboard", GSTDashboard.as_view()),

    # Trip Profitability & Cost Center
    path("profitability", TripProfitabilityList.as_view()),
    path("profitability/aggregate", TripProfitabilityAggregate.as_view()),
    path("cost-centers", TripCostCenterList.as_view()),
    path("trips/<uuid:trip_id>/profitability", TripProfitabilityDetail.as_view()),
    path("trips/<uuid:trip_id>/profitability/finalize", TripProfitabilityFinalize.as_view()),

    # Detention & Demurrage Automation
    path("detention/rules", DetentionRuleListCreate.as_view()),
    path("detention/rules/<uuid:rule_id>", DetentionRuleDetail.as_view()),
    path("detention/claims", DetentionClaimListCreate.as_view()),
    path("detention/claims/<uuid:claim_id>", DetentionClaimDetail.as_view()),
    path("detention/debit-notes", DetentionDebitNoteList.as_view()),
    path("dock-appointments/<uuid:appointment_id>/detention", DockAppointmentDetention.as_view()),

    # Fuel Indent & Wallet
    path("fuel/indents", FuelIndentRequestListCreate.as_view()),
    path("fuel/indents/<uuid:indent_id>", FuelIndentRequestDetail.as_view()),
    path("fuel/wallets", FuelWalletListCreate.as_view()),
    path("fuel/wallets/<uuid:wallet_id>", FuelWalletDetail.as_view()),
    path("fuel/wallets/<uuid:wallet_id>/transactions", FuelWalletTransactionList.as_view()),
    path("fuel/card-transactions", FuelCardTransactionList.as_view()),
    path("fuel/card-transactions/<uuid:tx_id>/match", FuelCardTransactionMatch.as_view()),
    path("fuel/card-transactions/import", FuelCardTransactionImport.as_view()),

    # Market Truck / Owner-Operator Management
    path("market/dashboard", MarketTruckDashboard.as_view()),
    path("market/owners", MarketTruckOwnerListCreate.as_view()),
    path("market/owners/<uuid:owner_id>", MarketTruckOwnerDetail.as_view()),
    path("market/owners/<uuid:owner_id>/verify", MarketTruckOwnerVerify.as_view()),
    path("market/owners/<uuid:owner_id>/performance", MarketTruckOwnerPerformance.as_view()),
    path("market/trucks", MarketTruckListCreate.as_view()),
    path("market/trucks/<uuid:truck_id>", MarketTruckDetail.as_view()),
    path("market/advances", MarketTruckAdvanceListCreate.as_view()),
    path("market/advances/<uuid:advance_id>", MarketTruckAdvanceDetail.as_view()),
    path("market/settlements", MarketTruckSettlementListCreate.as_view()),
    path("market/settlements/<uuid:settlement_id>", MarketTruckSettlementDetail.as_view()),
    path("market/payments", MarketTruckPaymentList.as_view()),
    path("market/deduction-rules", MarketTruckDeductionRuleListCreate.as_view()),
    path("market/deduction-rules/<uuid:rule_id>", MarketTruckDeductionRuleDetail.as_view()),

    # Load Marketplace
    path("marketplace/dashboard", MarketplaceDashboard.as_view()),
    path("marketplace/shippers", ShipperListCreate.as_view()),
    path("marketplace/shippers/<uuid:shipper_id>", ShipperDetail.as_view()),
    path("marketplace/transporters", TransporterListCreate.as_view()),
    path("marketplace/transporters/<uuid:transporter_id>", TransporterDetail.as_view()),
    path("marketplace/loads", FreightLoadListCreate.as_view()),
    path("marketplace/loads/<uuid:load_id>", FreightLoadDetail.as_view()),
    path("marketplace/loads/<uuid:load_id>/bids", LoadBidListCreate.as_view()),
    path("marketplace/bids/<uuid:bid_id>", LoadBidDetail.as_view()),
    path("marketplace/contracts", LoadContractListCreate.as_view()),
    path("marketplace/payments", LoadPaymentListCreate.as_view()),
    path("marketplace/payments/<uuid:payment_id>/release", LoadPaymentRelease.as_view()),
    path("marketplace/loads/<uuid:load_id>/review", LoadReviewCreate.as_view()),
    path("marketplace/disputes", MarketplaceDisputeListCreate.as_view()),
    path("marketplace/disputes/<uuid:dispute_id>", MarketplaceDisputeDetail.as_view()),

    # Predictive Maintenance
    path("maintenance/dashboard", PredictiveMaintenanceDashboard.as_view()),
    path("maintenance/predictions", MaintenancePredictionListCreate.as_view()),
    path("maintenance/predictions/<uuid:prediction_id>", MaintenancePredictionDetail.as_view()),
    path("maintenance/health-scores", VehicleHealthScoreList.as_view()),
    path("maintenance/health-scores/<uuid:vehicle_id>", VehicleHealthScoreDetail.as_view()),
    path("maintenance/sensor-readings", MaintenanceSensorReadingListCreate.as_view()),
    path("maintenance/rules", MaintenanceRuleListCreate.as_view()),
    path("maintenance/rules/<uuid:rule_id>", MaintenanceRuleDetail.as_view()),
    path("maintenance/alerts", MaintenanceAlertListCreate.as_view()),
    path("maintenance/alerts/<uuid:alert_id>", MaintenanceAlertDetail.as_view()),
    path("maintenance/work-order-templates", MaintenanceWorkOrderTemplateListCreate.as_view()),
    path("maintenance/work-order-templates/<uuid:template_id>", MaintenanceWorkOrderTemplateDetail.as_view()),

    # Cold-Chain Monitoring
    path("cold-chain/dashboard", ColdChainDashboard.as_view()),
    path("cold-chain/devices", ColdChainDeviceListCreate.as_view()),
    path("cold-chain/devices/<uuid:device_id>", ColdChainDeviceDetail.as_view()),
    path("cold-chain/devices/<uuid:device_id>/calibrate", ColdChainDeviceCalibrate.as_view()),
    path("cold-chain/shipments", ColdChainShipmentListCreate.as_view()),
    path("cold-chain/shipments/<uuid:shipment_id>", ColdChainShipmentDetail.as_view()),
    path("cold-chain/readings/ingest", ColdChainTemperatureReadingIngest.as_view()),
    path("cold-chain/shipments/<uuid:shipment_id>/readings", ColdChainTemperatureReadingList.as_view()),
    path("cold-chain/excursions", ColdChainExcursionListCreate.as_view()),
    path("cold-chain/excursions/<uuid:excursion_id>", ColdChainExcursionDetail.as_view()),
    path("cold-chain/reports", ColdChainComplianceReportListCreate.as_view()),
    path("cold-chain/reports/<uuid:report_id>", ColdChainComplianceReportDetail.as_view()),

    # Insurance & Claims Workspace
    path("insurance/dashboard", InsuranceDashboard.as_view()),
    path("insurance/policies", InsurancePolicyListCreate.as_view()),
    path("insurance/policies/<uuid:policy_id>", InsurancePolicyDetail.as_view()),
    path("insurance/claims", InsuranceClaimListCreate.as_view()),
    path("insurance/claims/<uuid:claim_id>", InsuranceClaimDetail.as_view()),
    path("insurance/claims/<uuid:claim_id>/documents", ClaimDocumentListCreate.as_view()),
    path("insurance/claims/<uuid:claim_id>/settlements", ClaimSettlementListCreate.as_view()),
    path("insurance/settlements/<uuid:settlement_id>/release", ClaimSettlementRelease.as_view()),
    path("insurance/premium-payments", InsurancePremiumPaymentListCreate.as_view()),
    path("insurance/premium-payments/<uuid:payment_id>/pay", InsurancePremiumPaymentPay.as_view()),
    path("insurance/renewals", InsuranceRenewalListCreate.as_view()),
    path("insurance/renewals/<uuid:renewal_id>", InsuranceRenewalDetail.as_view()),
    path("insurance/brokers", InsuranceBrokerListCreate.as_view()),

    # Document Lifecycle Management
    path("document-reminders", VehicleDocumentReminderListCreate.as_view()),
    path("document-reminders/<uuid:reminder_id>", VehicleDocumentReminderDetail.as_view()),
    path("document-renewals", VehicleDocumentRenewalListCreate.as_view()),
    path("document-renewals/<uuid:renewal_id>", VehicleDocumentRenewalDetail.as_view()),
    path("document-compliance", VehicleDocumentComplianceList.as_view()),
    path("document-compliance/<uuid:vehicle_id>", VehicleDocumentComplianceDetail.as_view()),
    path("document-lifecycle/dashboard", DocumentLifecycleDashboard.as_view()),

    path("<str:kind>", FleetDirectory.as_view()),
    path("<str:kind>/<uuid:object_id>", FleetDirectoryDetail.as_view()),
]
