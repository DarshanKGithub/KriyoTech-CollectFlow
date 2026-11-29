#!/usr/bin/env python3
"""
Script to fix ForeignKey references in fleet/models.py to use string references
for models that have been moved to other apps.
"""

import re

# Mapping of removed model names to their new app locations
MODEL_TO_APP = {
    # fleet_trips
    'FleetTrip': 'fleet_trips',
    'FleetTripManifestItem': 'fleet_trips',
    'FleetTripStop': 'fleet_trips',
    'FleetDriverSchedule': 'fleet_trips',
    'FleetResourceReservation': 'fleet_trips',
    'FleetDispatchPlan': 'fleet_trips',
    'FleetDispatchRouteAttempt': 'fleet_trips',
    'ReturnLoadOffer': 'fleet_trips',
    'ShipmentAccessLink': 'fleet_trips',
    'ShipmentNotice': 'fleet_trips',
    'FleetTripLocation': 'fleet_trips',
    'FleetTripLocationSample': 'fleet_trips',
    'FleetTripReschedule': 'fleet_trips',
    
    # fleet_vehicles
    'FleetVehicle': 'fleet_vehicles',
    'FleetVehicleDocument': 'fleet_vehicles',
    'FleetMaintenanceRecord': 'fleet_vehicles',
    'FleetMaintenanceWorkOrder': 'fleet_vehicles',
    'TyreBrand': 'fleet_vehicles',
    'TyreModel': 'fleet_vehicles',
    'Tyre': 'fleet_vehicles',
    'TyreRotation': 'fleet_vehicles',
    'TyreRetread': 'fleet_vehicles',
    'TyreRotationSchedule': 'fleet_vehicles',
    'PartCategory': 'fleet_vehicles',
    'SparePart': 'fleet_vehicles',
    'Workshop': 'fleet_vehicles',
    'WorkshopStock': 'fleet_vehicles',
    'StockMovement': 'fleet_vehicles',
    'StockAlert': 'fleet_vehicles',
    'Incident': 'fleet_vehicles',
    'IncidentAttachment': 'fleet_vehicles',
    'IncidentTimeline': 'fleet_vehicles',
    'RoadsideAssistanceVendor': 'fleet_vehicles',
    'FleetVehicleRegistration': 'fleet_vehicles',
    'FleetVehiclePerformance': 'fleet_vehicles',
    
    # fleet_drivers
    'FleetDriver': 'fleet_drivers',
    'DriverLeave': 'fleet_drivers',
    'DriverRestPeriod': 'fleet_drivers',
    'DriverSalaryRecord': 'fleet_drivers',
    'DriverExpenseSettlement': 'fleet_drivers',
    'DriverSalaryPayment': 'fleet_drivers',
    'DriverSalaryAdjustment': 'fleet_drivers',
    'DriverAdvance': 'fleet_drivers',
    'DriverAdvanceRecovery': 'fleet_drivers',
    'DriverPayPolicy': 'fleet_drivers',
    'DriverTripEarning': 'fleet_drivers',
    'DriverSafetyEvent': 'fleet_drivers',
    'DriverScoreCard': 'fleet_drivers',
    'DriverBonus': 'fleet_drivers',
    'FleetDriverViolation': 'fleet_drivers',
    'FleetDriverAttendance': 'fleet_drivers',
    'FleetDispatchChecklist': 'fleet_drivers',
    'FleetDispatchChecklistTemplate': 'fleet_drivers',
    'FleetDispatchChecklistItem': 'fleet_drivers',
    'FleetTripReschedule': 'fleet_trips',  # in fleet_trips
    'FleetDispatchException': 'fleet_drivers',
    
    # fleet_tracking
    'FleetTripLocation': 'fleet_tracking',
    'FleetTripLocationSample': 'fleet_tracking',
    'FleetGpsDevice': 'fleet_tracking',
    'FleetGeofence': 'fleet_tracking',
    'FleetGeofenceVersion': 'fleet_tracking',
    'FleetGeofenceTripState': 'fleet_tracking',
    'FleetGeofenceEvent': 'fleet_tracking',
    'FleetStopEpisode': 'fleet_tracking',
    'FleetGeofenceDwellEpisode': 'fleet_tracking',
    'FleetRouteProviderAttempt': 'fleet_tracking',
    'FleetRouteSnapshot': 'fleet_tracking',
    'FleetRouteDeviationEpisode': 'fleet_tracking',
    'FleetStopEpisode': 'fleet_tracking',
    'FleetGeofenceDwellEpisode': 'fleet_tracking',
    'FleetRouteProviderAttempt': 'fleet_tracking',
    'FleetRouteSnapshot': 'fleet_tracking',
    'FleetRouteDeviationEpisode': 'fleet_tracking',
    
    # fleet_compliance
    'FleetVehicleDocument': 'fleet_compliance',
    'FleetMaintenanceRecord': 'fleet_compliance',
    'FleetMaintenanceWorkOrder': 'fleet_compliance',
    'VehicleDocumentReminder': 'fleet_compliance',
    'VehicleDocumentRenewal': 'fleet_compliance',
    'VehicleDocumentCompliance': 'fleet_compliance',
    'AIS140Device': 'fleet_compliance',
    'AIS140Alert': 'fleet_compliance',
    'AIS140Certificate': 'fleet_compliance',
    'AIS140ComplianceReport': 'fleet_compliance',
    
    # fleet_billing
    'TransportOrder': 'fleet_billing',
    'LorryReceiptSequence': 'fleet_billing',
    'LorryReceipt': 'fleet_billing',
    'LorryReceiptTemplate': 'fleet_billing',
    'TripRevenueLine': 'fleet_billing',
    'TripExpenseLine': 'fleet_billing',
    'TripProfitabilitySummary': 'fleet_billing',
    'TripCostCenter': 'fleet_billing',
    'CustomerBillingContract': 'fleet_billing',
    'CustomerServiceRate': 'fleet_billing',
    'TripBillableService': 'fleet_billing',
    'TransportInvoice': 'fleet_billing',
    'TransportCollection': 'fleet_billing',
    'TransportCreditNote': 'fleet_billing',
    'TripDeliveryProof': 'fleet_billing',
    
    # fleet_fuel
    'FleetTollTransaction': 'fleet_fuel',
    'FleetFuelBudget': 'fleet_fuel',
    'FuelIndentRequest': 'fleet_fuel',
    'FuelWallet': 'fleet_fuel',
    'FuelWalletTransaction': 'fleet_fuel',
    'FleetFuelCardTransaction': 'fleet_fuel',
    'FleetFASTagTransaction': 'fleet_fuel',
    
    # fleet_marketplace
    'Shipper': 'fleet_marketplace',
    'Transporter': 'fleet_marketplace',
    'FreightLoad': 'fleet_marketplace',
    'LoadBid': 'fleet_marketplace',
    'LoadContract': 'fleet_marketplace',
    'LoadPayment': 'fleet_marketplace',
    'LoadReview': 'fleet_marketplace',
    'MarketplaceDispute': 'fleet_marketplace',
    
    # fleet_ev
    'EVChargingStation': 'fleet_ev',
    'EVChargingSession': 'fleet_ev',
    'EVBatteryHealthLog': 'fleet_ev',
    'EVChargingCost': 'fleet_ev',
    'EVRoutePlan': 'fleet_ev',
    'EVRangeEstimate': 'fleet_ev',
    
    # fleet_cold_chain
    'ColdChainDevice': 'fleet_cold_chain',
    'ColdChainShipment': 'fleet_cold_chain',
    'ColdChainTemperatureReading': 'fleet_cold_chain',
    'ColdChainExcursion': 'fleet_cold_chain',
    'ColdChainComplianceReport': 'fleet_cold_chain',
    
    # fleet_insurance
    'InsurancePolicy': 'fleet_insurance',
    'InsuranceClaim': 'fleet_insurance',
    'ClaimDocument': 'fleet_insurance',
    'ClaimSettlement': 'fleet_insurance',
    'InsurancePremiumPayment': 'fleet_insurance',
    'InsuranceRenewal': 'fleet_insurance',
    'InsuranceBroker': 'fleet_insurance',
    
    # fleet_predictive
    'MaintenancePrediction': 'fleet_predictive',
    'VehicleHealthScore': 'fleet_predictive',
    'MaintenanceSensorReading': 'fleet_predictive',
    'MaintenanceRule': 'fleet_predictive',
    'MaintenanceAlert': 'fleet_predictive',
    'MaintenanceWorkOrderTemplate': 'fleet_predictive',
    
    # fleet_cold_chain
    'ColdChainDevice': 'fleet_cold_chain',
    'ColdChainShipment': 'fleet_cold_chain',
    'ColdChainTemperatureReading': 'fleet_cold_chain',
    'ColdChainExcursion': 'fleet_cold_chain',
    'ColdChainComplianceReport': 'fleet_cold_chain',
    
    # fleet_insurance
    'InsurancePolicy': 'fleet_insurance',
    'InsuranceClaim': 'fleet_insurance',
    'ClaimDocument': 'fleet_insurance',
    'ClaimSettlement': 'fleet_insurance',
    'InsurancePremiumPayment': 'fleet_insurance',
    'InsuranceRenewal': 'fleet_insurance',
    'InsuranceBroker': 'fleet_insurance',
    
    # fleet_predictive
    'MaintenancePrediction': 'fleet_predictive',
    'VehicleHealthScore': 'fleet_predictive',
    'MaintenanceSensorReading': 'fleet_predictive',
    'MaintenanceRule': 'fleet_predictive',
    'MaintenanceAlert': 'fleet_predictive',
    'MaintenanceWorkOrderTemplate': 'fleet_predictive',
    
    # fleet_cold_chain
    'ColdChainDevice': 'fleet_cold_chain',
    'ColdChainShipment': 'fleet_cold_chain',
    'ColdChainTemperatureReading': 'fleet_cold_chain',
    'ColdChainExcursion': 'fleet_cold_chain',
    'ColdChainComplianceReport': 'fleet_cold_chain',
    
    # fleet_insurance
    'InsurancePolicy': 'fleet_insurance',
    'InsuranceClaim': 'fleet_insurance',
    'ClaimDocument': 'fleet_insurance',
    'ClaimSettlement': 'fleet_insurance',
    'InsurancePremiumPayment': 'fleet_insurance',
    'InsuranceRenewal': 'fleet_insurance',
    'InsuranceBroker': 'fleet_insurance',
    
    # fleet_predictive
    'MaintenancePrediction': 'fleet_predictive',
    'VehicleHealthScore': 'fleet_predictive',
    'MaintenanceSensorReading': 'fleet_predictive',
    'MaintenanceRule': 'fleet_predictive',
    'MaintenanceAlert': 'fleet_predictive',
    'MaintenanceWorkOrderTemplate': 'fleet_predictive',
    
    # fleet_marketplace
    'Shipper': 'fleet_marketplace',
    'Transporter': 'fleet_marketplace',
    'FreightLoad': 'fleet_marketplace',
    'LoadBid': 'fleet_marketplace',
    'LoadContract': 'fleet_marketplace',
    'LoadPayment': 'fleet_marketplace',
    'LoadReview': 'fleet_marketplace',
    'MarketplaceDispute': 'fleet_marketplace',
    
    # fleet_market_truck
    'MarketTruckOwner': 'fleet_market_truck',
    'MarketTruck': 'fleet_market_truck',
    'MarketTruckAdvance': 'fleet_market_truck',
    'MarketTruckTripSettlement': 'fleet_market_truck',
    'MarketTruckPayment': 'fleet_market_truck',
    'MarketTruckDeductionRule': 'fleet_market_truck',
}

# Models that remain in fleet (should NOT be converted to string references)
MODELS_KEEP_IN_FLEET = {
    'FleetCustomer',
    'CustomerScoreCard',
    'FleetDock',
    'DockAppointment',
    'DetentionRule',
    'DetentionClaim',
    'DetentionDebitNote',
    'FreightImportBatch',
    'FreightImportRow',
    'FleetLogisticsDocument',
    'FleetExceptionCase',
    'FleetReminderDelivery',
    'FleetFollowUp',
    'TDSConfig',
    'VendorTDSProfile',
    'TDSDeduction',
    'TDSReturn',
    'TDSReconciliation',
    'GSTReconciliationConfig',
    'GSTInvoice',
    'GSTEwayBill',
    'GSTReconciliation',
    'GSTComplianceReport',
    'GSTVendorScore',
    'FleetCustomerLocation',
    'FleetCustomerPricing',
    'FleetCustomerCredit',
    'FleetCustomerDocument',
    'FleetCustomerCommunication',
    'FleetCustomer',
    'CustomerScoreCard',
    'FleetDock',
    'DockAppointment',
    'DetentionRule',
    'DetentionClaim',
    'DetentionDebitNote',
    'FreightImportBatch',
    'FreightImportRow',
    'FleetLogisticsDocument',
    'FleetExceptionCase',
    'FleetReminderDelivery',
    'FleetFollowUp',
    'TDSConfig',
    'VendorTDSProfile',
    'TDSDeduction',
    'TDSReturn',
    'TDSReconciliation',
    'GSTReconciliationConfig',
    'GSTInvoice',
    'GSTEwayBill',
    'GSTReconciliation',
    'GSTComplianceReport',
    'GSTVendorScore',
    'FleetCustomerLocation',
    'FleetCustomerPricing',
    'FleetCustomerCredit',
    'FleetCustomerDocument',
    'FleetCustomerCommunication',
    'FleetCustomer',
    'FleetDock',
    'DockAppointment',
    'DetentionRule',
    'DetentionClaim',
    'DetentionDebitNote',
    'FreightImportBatch',
    'FreightImportRow',
    'FleetLogisticsDocument',
    'FleetExceptionCase',
    'FleetReminderDelivery',
    'FleetFollowUp',
    'TDSConfig',
    'VendorTDSProfile',
    'TDSDeduction',
    'TDSReturn',
    'TDSReconciliation',
    'GSTReconciliationConfig',
    'GSTInvoice',
    'GSTEwayBill',
    'GSTReconciliation',
    'GSTComplianceReport',
    'GSTVendorScore',
    'FleetCustomerLocation',
    'FleetCustomerPricing',
    'FleetCustomerCredit',
    'FleetCustomerDocument',
    'FleetCustomerCommunication',
}

def fix_foreign_keys():
    """Replace direct model references with string references for moved models."""
    
    with open('fleet/models.py', 'r') as f:
        content = f.read()
    
    # Pattern to match models.ForeignKey(ModelName, ...)
    # We need to replace models.ForeignKey(ModelName, ...) with models.ForeignKey('app_label.ModelName', ...)
    # for models that have been moved.
    
    # Build regex pattern for all moved models
    moved_models = set(MODEL_TO_APP.keys()) - MODELS_KEEP_IN_FLEET
    
    # Sort by length descending to match longer names first
    moved_models_sorted = sorted(moved_models, key=len, reverse=True)
    
    content = open('fleet/models.py', 'r').read()
    
    changes = 0
    for model_name in moved_models_sorted:
        # Skip if model is kept in fleet
        if model_name in MODELS_KEEP_IN_FLEET:
            continue
            
        app_label = MODEL_TO_APP.get(model_name)
        if not app_label:
            continue
            
        # Pattern to match: models.ForeignKey(ModelName, ...)
        # Replace with: models.ForeignKey('app_label.ModelName', ...
        pattern = rf'models\.ForeignKey\(\s*{re.escape(model_name)}\s*,'
        replacement = f'models.ForeignKey(\'{app_label}.{model_name}\','
        
        new_content = re.sub(pattern, replacement, content)
        if new_content != content:
            content = new_content
            print(f"Fixed: models.ForeignKey({model_name}, -> models.ForeignKey('{app_label}.{model_name}',")
    
    # Write back
    with open('fleet/models.py', 'w') as f:
        f.write(content)
    
    print("Done fixing ForeignKey references!")

if __name__ == '__main__':
    import re
    fix_foreign_keys()