#!/usr/bin/env python3
"""
Script to clean fleet/models.py by removing models that have been extracted to new apps.
Keeps only abstract base classes and models not yet extracted.
"""

import re

# Models that have been moved to new apps (should be REMOVED from fleet/models.py)
MODELS_TO_REMOVE = {
    # fleet_trips (13 models)
    'FleetTrip',
    'FleetTripManifestItem',
    'FleetTripStop',
    'FleetDriverSchedule',
    'FleetResourceReservation',
    'FleetDispatchPlan',
    'FleetDispatchRouteAttempt',
    'ReturnLoadOffer',
    'ShipmentAccessLink',
    'ShipmentNotice',
    'FleetTripLocation',
    'FleetTripLocationSample',
    'FleetTripReschedule',
    
    # fleet_vehicles (22 models)
    'FleetVehicle',
    'FleetVehicleDocument',
    'FleetMaintenanceRecord',
    'FleetMaintenanceWorkOrder',
    'TyreBrand',
    'TyreModel',
    'Tyre',
    'TyreRotation',
    'TyreRetread',
    'TyreRotationSchedule',
    'PartCategory',
    'SparePart',
    'Workshop',
    'WorkshopStock',
    'StockMovement',
    'StockAlert',
    'Incident',
    'IncidentAttachment',
    'IncidentTimeline',
    'RoadsideAssistanceVendor',
    'FleetVehicleRegistration',
    'FleetVehiclePerformance',
    
    # fleet_drivers (21 models)
    'FleetDriver',
    'DriverLeave',
    'DriverRestPeriod',
    'DriverSalaryRecord',
    'DriverExpenseSettlement',
    'DriverSalaryPayment',
    'DriverSalaryAdjustment',
    'DriverAdvance',
    'DriverAdvanceRecovery',
    'DriverPayPolicy',
    'DriverTripEarning',
    'DriverSafetyEvent',
    'DriverScoreCard',
    'DriverBonus',
    'FleetDriverViolation',
    'FleetDriverAttendance',
    'FleetDispatchChecklist',
    'FleetDispatchChecklistTemplate',
    'FleetDispatchChecklistItem',
    'FleetTripReschedule',  # also in fleet_trips
    'FleetDispatchException',
    
    # fleet_tracking (13 models)
    'FleetTripLocation',
    'FleetTripLocationSample',
    'FleetGpsDevice',
    'FleetGeofence',
    'FleetGeofenceVersion',
    'FleetGeofenceTripState',
    'FleetGeofenceEvent',
    'FleetStopEpisode',
    'FleetGeofenceDwellEpisode',
    'FleetRouteProviderAttempt',
    'FleetRouteSnapshot',
    'FleetRouteDeviationEpisode',
    'FleetStopEpisode',
    
    # fleet_compliance (11 models)
    'FleetVehicleDocument',  # duplicate with fleet_vehicles
    'FleetMaintenanceRecord',  # duplicate with fleet_vehicles
    'FleetMaintenanceWorkOrder',  # duplicate with fleet_vehicles
    'VehicleDocumentReminder',
    'VehicleDocumentRenewal',
    'VehicleDocumentCompliance',
    'AIS140Device',
    'AIS140Alert',
    'AIS140Certificate',
    'AIS140ComplianceReport',
    
    # fleet_billing (15 models)
    'TransportOrder',
    'LorryReceiptSequence',
    'LorryReceipt',
    'LorryReceiptTemplate',
    'TripRevenueLine',
    'TripExpenseLine',
    'TripProfitabilitySummary',
    'TripCostCenter',
    'CustomerBillingContract',
    'CustomerServiceRate',
    'TripBillableService',
    'TransportInvoice',
    'TransportCollection',
    'TransportCreditNote',
    'TripDeliveryProof',
    
    # fleet_fuel (7 models)
    'FleetTollTransaction',
    'FleetFuelBudget',
    'FuelIndentRequest',
    'FuelWallet',
    'FuelWalletTransaction',
    'FleetFuelCardTransaction',
    'FleetFASTagTransaction',
    
    # fleet_marketplace (8 models)
    'Shipper',
    'Transporter',
    'FreightLoad',
    'LoadBid',
    'LoadContract',
    'LoadPayment',
    'LoadReview',
    'MarketplaceDispute',
    
    # fleet_ev (6 models)
    'EVChargingStation',
    'EVChargingSession',
    'EVBatteryHealthLog',
    'EVChargingCost',
    'EVRoutePlan',
    'EVRangeEstimate',
    
    # fleet_cold_chain (5 models)
    'ColdChainDevice',
    'ColdChainShipment',
    'ColdChainTemperatureReading',
    'ColdChainExcursion',
    'ColdChainComplianceReport',
    
    # fleet_insurance (7 models)
    'InsurancePolicy',
    'InsuranceClaim',
    'ClaimDocument',
    'ClaimSettlement',
    'InsurancePremiumPayment',
    'InsuranceRenewal',
    'InsuranceBroker',
    
    # fleet_predictive (6 models)
    'MaintenancePrediction',
    'VehicleHealthScore',
    'MaintenanceSensorReading',
    'MaintenanceRule',
    'MaintenanceAlert',
    'MaintenanceWorkOrderTemplate',
    
    # fleet_cold_chain (5 models)
    'ColdChainDevice',
    'ColdChainShipment',
    'ColdChainTemperatureReading',
    'ColdChainExcursion',
    'ColdChainComplianceReport',
    
    # fleet_insurance (7 models)
    'InsurancePolicy',
    'InsuranceClaim',
    'ClaimDocument',
    'ClaimSettlement',
    'InsurancePremiumPayment',
    'InsuranceRenewal',
    'InsuranceBroker',
    
    # fleet_predictive (6 models)
    'MaintenancePrediction',
    'VehicleHealthScore',
    'MaintenanceSensorReading',
    'MaintenanceRule',
    'MaintenanceAlert',
    'MaintenanceWorkOrderTemplate',
    
    # fleet_marketplace (8 models)
    'Shipper',
    'Transporter',
    'FreightLoad',
    'LoadBid',
    'LoadContract',
    'LoadPayment',
    'LoadReview',
    'MarketplaceDispute',
    
    # fleet_ev (6 models)
    'EVChargingStation',
    'EVChargingSession',
    'EVBatteryHealthLog',
    'EVChargingCost',
    'EVRoutePlan',
    'EVRangeEstimate',
    
    # fleet_cold_chain (5 models)
    'ColdChainDevice',
    'ColdChainShipment',
    'ColdChainTemperatureReading',
    'ColdChainExcursion',
    'ColdChainComplianceReport',
    
    # fleet_insurance (7 models)
    'InsurancePolicy',
    'InsuranceClaim',
    'ClaimDocument',
    'ClaimSettlement',
    'InsurancePremiumPayment',
    'InsuranceRenewal',
    'InsuranceBroker',
    
    # fleet_predictive (6 models)
    'MaintenancePrediction',
    'VehicleHealthScore',
    'MaintenanceSensorReading',
    'MaintenanceRule',
    'MaintenanceAlert',
    'MaintenanceWorkOrderTemplate',
    
    # fleet_market_truck (6 models)
    'MarketTruckOwner',
    'MarketTruck',
    'MarketTruckAdvance',
    'MarketTruckTripSettlement',
    'MarketTruckPayment',
    'MarketTruckDeductionRule',
}

# Models to KEEP in fleet/models.py (abstract base classes and not-yet-extracted)
MODELS_TO_KEEP = {
    # Abstract base classes (if any)
    # Add any models that haven't been extracted yet
}

def clean_models_file():
    """Read fleet/models.py and remove models that have been extracted."""
    
    with open('fleet/models.py', 'r') as f:
        content = f.read()
    
    lines = content.splitlines(keepends=True)
    total_lines = len(lines)
    
    # Find all class definitions
    class_pattern = re.compile(r'^class\s+(\w+)\s*\(.*models\.Model')
    
    # Find line numbers of all class definitions
    class_starts = []
    for i, line in enumerate(lines):
        match = class_pattern.match(line)
        if match:
            class_name = match.group(1)
            class_starts.append((i, class_name))
    
    # Add end sentinel
    class_starts.append((len(lines), None))
    
    # Determine which class blocks to keep
    keep_blocks = []
    for i, (start_line, class_name) in enumerate(class_starts[:-1]):
        end_line = class_starts[i + 1][0]
        should_keep = class_name not in MODELS_TO_REMOVE
        keep_blocks.append((start_line, end_line, should_keep, class_name))
    
    # Build new content
    new_lines = []
    for start, end, should_keep, class_name in keep_blocks:
        if should_keep:
            new_lines.extend(lines[start:end])
        else:
            print(f"Removing: {class_name} (lines {start+1}-{end})")
    
    # Write cleaned file
    with open('fleet/models.py', 'w') as f:
        f.write(''.join(new_lines))
    
    print(f"\nDone! Kept {sum(1 for _, _, k, _ in keep_blocks if k)} models, removed {sum(1 for _, _, k, _ in keep_blocks if not k)} models.")

if __name__ == '__main__':
    import re
    clean_models_file()