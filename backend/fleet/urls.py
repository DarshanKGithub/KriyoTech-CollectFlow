from django.urls import path
from .exceptions import FleetExceptions, FleetExceptionDetail
from .routing import RouteEtaHistory, RouteIntegration
from .shipment_portal import ShipmentLinks, PublicShipment
from .customer_notifications import CustomerNotificationStatus, WhatsAppDeliveryWebhook
from .operations import DockDetentionAction, FuelManagement, MaintenanceReliability, MaintenanceReturnToService, ReturnLoadHistory, ReturnLoadCancel
from .geofence_views import FleetGeofenceDetail, FleetGeofenceEvents, FleetGeofences
from .gps_providers import FleetGpsDeviceDetail, FleetGpsDevices, FleetGpsProviderIntake
from .traccar import FleetTraccarPositions
from .dispatch import FleetDispatchRecommendations
from .dispatch_planning import FleetDispatchPlanOptimize, FleetDispatchPlanConfirm, FleetDriverSchedules, FleetDriverScheduleDetail, FleetTripStopAction
from .lrs import LorryReceiptCancel, LorryReceipts, LorryReceiptPdfDownload, LorryReceiptGenerateEWayBill
from .pod import TripPodDownload, TripPodVerification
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

from .ai_services import RouteCostEstimateView, FuelAnomalyDetectionView, OperationsCopilotView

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

    path("<str:kind>", FleetDirectory.as_view()),
    path("<str:kind>/<uuid:object_id>", FleetDirectoryDetail.as_view()),
]
