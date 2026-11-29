# Branch & Feature Mapping Guide

> **Reference document for team assignments** — Each feature branch owns specific models and endpoints. Teams work independently on their branch with zero conflicts.

---

## 📋 Branch Overview

| # | Branch | App | Domain | Models | Endpoints |
|---|--------|-----|--------|--------|-----------|
| 1 | `feature/extract-trips-domain` | `fleet_trips` | Trips & Dispatch | 13 | 15 |
| 2 | `feature/extract-vehicles-domain` | `fleet_vehicles` | Vehicles & Maintenance | 22 | 34 |
| 3 | `feature/extract-drivers-domain` | `fleet_drivers` | Drivers & Payroll | 21 | 37 |
| 4 | `feature/extract-tracking-domain` | `fleet_tracking` | GPS & Tracking | 13 | 18 |
| 5 | `feature/extract-compliance-domain` | `fleet_compliance` | Compliance & Documents | 11 | 24 |
| 6 | `feature/extract-billing-domain` | `fleet_billing` | Billing & AR | 15 | 25 |
| 7 | `feature/extract-fuel-domain` | `fleet_fuel` | Fuel & Expenses | 7 | 22 |
| 8 | `feature/extract-marketplace-domain` | `fleet_marketplace` | Marketplace | 8 | 25 |
| 9 | `feature/extract-ev-domain` | `fleet_ev` | EV Fleet | 6 | 18 |
| 10 | `feature/extract-cold-chain-domain` | `fleet_cold_chain` | Cold Chain | 5 | 18 |
| 11 | `feature/extract-insurance-domain` | `fleet_insurance` | Insurance & Claims | 7 | 25 |
| 12 | `feature/extract-predictive-domain` | `fleet_predictive` | Predictive Maintenance | 6 | 18 |
| 13 | `feature/extract-market-truck-domain` | `fleet_market_truck` | Market Truck / Owner-Ops | 6 | 25 |

---

## 🎯 Team Assignments

### 1. Team Dispatch — `feature/extract-trips-domain`
**App:** `fleet_trips` | **Base Path:** `/api/v1/fleet/trips/`

| Model | Endpoints | Key Files |
|-------|-----------|-----------|
| `FleetTrip` | CRUD + actions (start, load, complete, submit, approve, reject, cancel) | `models.py`, `views.py` |
| `FleetTripStop` | CRUD stops | `models.py`, `views.py` |
| `FleetTripManifestItem` | Manifest management | `models.py` |
| `FleetDriverSchedule` | Scheduling | `models.py`, `views.py` |
| `FleetResourceReservation` | Resource booking | `models.py` |
| `FleetDispatchPlan` | AI dispatch | `models.py`, `views.py` |
| `FleetDispatchRouteAttempt` | Route attempts | `models.py` |
| `ReturnLoadOffer` | Return loads | `models.py`, `views.py` |
| `ShipmentAccessLink` | Public tracking | `models.py`, `views.py` |
| `ShipmentNotice` | Notifications | `models.py` |
| `FleetTripLocation` | GPS locations | `models.py` |
| `FleetTripLocationSample` | GPS history | `models.py` |
| `FleetTripReschedule` | Rescheduling | `models.py`, `views.py` |

**URLs:** `/api/v1/fleet/trips/` (15 endpoints)

---

### 2. Team Fleet Ops — `feature/extract-vehicles-domain`
**App:** `fleet_vehicles` | **Base Path:** `/api/v1/fleet/vehicles/`

| Model | Endpoints | Key Files |
|-------|-----------|-----------|
| `FleetVehicle` | CRUD + registration + performance | `models.py`, `views.py` |
| `FleetVehicleDocument` | Document management | `models.py`, `views.py` |
| `FleetMaintenanceRecord` | Maintenance history | `models.py`, `views.py` |
| `FleetMaintenanceWorkOrder` | Work orders + actions | `models.py`, `views.py` |
| `TyreBrand` / `TyreModel` / `Tyre` | Tyre lifecycle | `models.py`, `views.py` |
| `TyreRotation` / `TyreRetread` | Rotations & retreads | `models.py`, `views.py` |
| `TyreRotationSchedule` | Schedules | `models.py`, `views.py` |
| `PartCategory` / `SparePart` / `Workshop` | Inventory | `models.py`, `views.py` |
| `WorkshopStock` / `StockMovement` / `StockAlert` | Stock mgmt | `models.py`, `views.py` |
| `Incident` / `IncidentAttachment` / `IncidentTimeline` | Incidents | `models.py`, `views.py` |
| `RoadsideAssistanceVendor` | Roadside help | `models.py`, `views.py` |
| `FleetVehicleRegistration` | Registration details | `models.py`, `views.py` |
| `FleetVehiclePerformance` | Performance metrics | `models.py`, `views.py` |

**URLs:** `/api/v1/fleet/vehicles/` (34 endpoints)

---

### 3. Team HR/Payroll — `feature/extract-drivers-domain`
**App:** `fleet_drivers` | **Base Path:** `/api/v1/fleet/drivers/`

| Model | Endpoints | Key Files |
|-------|-----------|-----------|
| `FleetDriver` | CRUD + compliance | `models.py`, `views.py` |
| `DriverLeave` | Leave mgmt + actions | `models.py`, `views.py` |
| `DriverRestPeriod` | Rest periods | `models.py`, `views.py` |
| `FleetDriverSchedule` | Schedules | `models.py`, `views.py` |
| `DriverSalaryRecord` | Salary records + actions | `models.py`, `views.py` |
| `DriverExpenseSettlement` | Expenses | `models.py` |
| `DriverSalaryPayment` | Payments | `models.py`, `views.py` |
| `DriverSalaryAdjustment` | Adjustments + actions | `models.py`, `views.py` |
| `DriverAdvance` / `DriverAdvanceRecovery` | Advances | `models.py`, `views.py` |
| `DriverPayPolicy` | Pay policies | `models.py`, `views.py` |
| `DriverTripEarning` | Trip earnings | `models.py` |
| `DriverSafetyEvent` | Safety events | `models.py`, `views.py` |
| `DriverScoreCard` | Scorecards + bulk calc | `models.py`, `views.py` |
| `DriverBonus` | Bonuses + actions | `models.py`, `views.py` |
| `FleetDriverViolation` | Violations + actions | `models.py`, `views.py` |
| `FleetDriverAttendance` | Attendance | `models.py`, `views.py` |
| `FleetDispatchChecklist` / `Template` / `Item` | Checklists | `models.py`, `views.py` |
| `FleetTripReschedule` | Rescheduling + actions | `models.py`, `views.py` |
| `FleetDispatchException` | Exceptions + actions | `models.py`, `views.py` |

**URLs:** `/api/v1/fleet/drivers/` (37 endpoints)

---

### 4. Team IoT/Tracking — `feature/extract-tracking-domain`
**App:** `fleet_tracking` | **Base Path:** `/api/v1/fleet/tracking/`

| Model | Endpoints | Key Files |
|-------|-----------|-----------|
| `FleetTripLocation` | Current GPS | `models.py`, `views.py` |
| `FleetTripLocationSample` | GPS history | `models.py`, `views.py` |
| `FleetGpsDevice` | GPS devices | `models.py`, `views.py` |
| `FleetGeofence` / `Version` / `TripState` / `Event` | Geofencing | `models.py`, `views.py` |
| `FleetStopEpisode` | Stop episodes | `models.py` |
| `FleetGeofenceDwellEpisode` | Dwell episodes | `models.py` |
| `FleetRouteProviderAttempt` / `RouteSnapshot` / `RouteDeviationEpisode` | Routing | `models.py`, `views.py` |
| `FleetGpsDevice` | GPS devices | `models.py`, `views.py` |

**URLs:** `/api/v1/fleet/tracking/` (18 endpoints)

---

### 5. Team Compliance — `feature/extract-compliance-domain`
**App:** `fleet_compliance` | **Base Path:** `/api/v1/fleet/compliance/`

| Model | Endpoints | Key Files |
|-------|-----------|-----------|
| `FleetVehicleDocument` | Vehicle docs | `models.py`, `views.py` |
| `VehicleDocumentReminder` | Reminders + actions | `models.py`, `views.py` |
| `VehicleDocumentRenewal` | Renewals + actions | `models.py`, `views.py` |
| `VehicleDocumentCompliance` | Compliance status | `models.py`, `views.py` |
| `AIS140Device` / `Alert` / `Certificate` / `ComplianceReport` | AIS-140 | `models.py`, `views.py` |

**URLs:** `/api/v1/fleet/compliance/` (24 endpoints)

---

### 6. Team Finance/AR — `feature/extract-billing-domain`
**App:** `fleet_billing` | **Base Path:** `/api/v1/fleet/billing/`

| Model | Endpoints | Key Files |
|-------|-----------|-----------|
| `TransportOrder` | CRUD | `models.py`, `views.py` |
| `LorryReceiptSequence` / `LorryReceipt` / `Template` | LR mgmt | `models.py`, `views.py` |
| `TripRevenueLine` / `TripExpenseLine` | Revenue/expense lines | `models.py`, `views.py` |
| `TripProfitabilitySummary` | Profitability + actions | `models.py`, `views.py` |
| `TripCostCenter` | Cost centers | `models.py`, `views.py` |
| `CustomerBillingContract` / `CustomerServiceRate` | Contracts | `models.py`, `views.py` |
| `TripBillableService` | Billable services | `models.py`, `views.py` |
| `TransportInvoice` | Invoices + actions | `models.py`, `views.py` |
| `TransportCollection` | Collections | `models.py`, `views.py` |
| `TransportCreditNote` | Credit notes | `models.py`, `views.py` |
| `TripDeliveryProof` | Delivery proof | `models.py`, `views.py` |

**URLs:** `/api/v1/fleet/billing/` (25 endpoints)

---

### 7. Team Finance/Ops — `feature/extract-fuel-domain`
**App:** `fleet_fuel` | **Base Path:** `/api/v1/fleet/fuel/`

| Model | Endpoints | Key Files |
|-------|-----------|-----------|
| `FleetTollTransaction` | Toll mgmt + actions | `models.py`, `views.py` |
| `FleetFuelBudget` | Budgets | `models.py`, `views.py` |
| `FuelIndentRequest` | Indents + actions | `models.py`, `views.py` |
| `FuelWallet` / `FuelWalletTransaction` | Wallets + transactions | `models.py`, `views.py` |
| `FleetFuelCardTransaction` | Card transactions + actions | `models.py`, `views.py` |
| `FleetFASTagTransaction` | FASTag + actions | `models.py`, `views.py` |

**URLs:** `/api/v1/fleet/fuel/` (22 endpoints)

---

### 8. Team Business Dev — `feature/extract-marketplace-domain`
**App:** `fleet_marketplace` | **Base Path:** `/api/v1/fleet/marketplace/`

| Model | Endpoints | Key Files |
|-------|-----------|-----------|
| `Shipper` | CRUD + verify/suspend/activate | `models.py`, `views.py` |
| `Transporter` | CRUD + verify/suspend/activate | `models.py`, `views.py` |
| `FreightLoad` | CRUD + lifecycle actions | `models.py`, `views.py` |
| `LoadBid` | Bids + actions | `models.py`, `views.py` |
| `LoadContract` | Contracts + actions | `models.py`, `views.py` |
| `LoadPayment` | Payments + actions | `models.py`, `views.py` |
| `LoadReview` | Reviews | `models.py`, `views.py` |
| `MarketplaceDispute` | Disputes + actions | `models.py`, `views.py` |

**URLs:** `/api/v1/fleet/marketplace/` (25 endpoints)

---

### 9. Team Sustainability — `feature/extract-ev-domain`
**App:** `fleet_ev` | **Base Path:** `/api/v1/fleet/ev/`

| Model | Endpoints | Key Files |
|-------|-----------|-----------|
| `EVChargingStation` | CRUD + status actions | `models.py`, `views.py` |
| `EVChargingSession` | Sessions + lifecycle actions | `models.py`, `views.py` |
| `EVBatteryHealthLog` | Battery health | `models.py`, `views.py` |
| `EVChargingCost` | Costs | `models.py`, `views.py` |
| `EVRoutePlan` | Route plans + actions | `models.py`, `views.py` |
| `EVRangeEstimate` | Range estimates | `models.py`, `views.py` |

**URLs:** `/api/v1/fleet/ev/` (18 endpoints)

---

### 10. Team Cold Chain — `feature/extract-cold-chain-domain`
**App:** `fleet_cold_chain` | **Base Path:** `/api/v1/fleet/cold-chain/`

| Model | Endpoints | Key Files |
|-------|-----------|-----------|
| `ColdChainDevice` | Devices + calibrate | `models.py`, `views.py` |
| `ColdChainShipment` | Shipments + lifecycle actions | `models.py`, `views.py` |
| `ColdChainTemperatureReading` | Readings (ingest + query) | `models.py`, `views.py` |
| `ColdChainExcursion` | Excursions + actions | `models.py`, `views.py` |
| `ColdChainComplianceReport` | Reports + actions | `models.py`, `views.py` |

**URLs:** `/api/v1/fleet/cold-chain/` (18 endpoints)

---

### 11. Team Insurance — `feature/extract-insurance-domain`
**App:** `fleet_insurance` | **Base Path:** `/api/v1/fleet/insurance/`

| Model | Endpoints | Key Files |
|-------|-----------|-----------|
| `InsurancePolicy` | CRUD + actions | `models.py`, `views.py` |
| `InsuranceClaim` | CRUD + lifecycle actions | `models.py`, `views.py` |
| `ClaimDocument` | Documents | `models.py`, `views.py` |
| `ClaimSettlement` | Settlements + actions | `models.py`, `views.py` |
| `InsurancePremiumPayment` | Premiums + actions | `models.py`, `views.py` |
| `InsuranceRenewal` | Renewals + actions | `models.py`, `views.py` |
| `InsuranceBroker` | Brokers | `models.py`, `views.py` |

**URLs:** `/api/v1/fleet/insurance/` (25 endpoints)

---

### 11. Team Data Science — `feature/extract-predictive-domain`
**App:** `fleet_predictive` | **Base Path:** `/api/v1/fleet/predictive/`

| Model | Endpoints | Key Files |
|-------|-----------|-----------|
| `MaintenancePrediction` | Predictions + actions | `models.py`, `views.py` |
| `VehicleHealthScore` | Scores + bulk compute | `models.py`, `views.py` |
| `MaintenanceSensorReading` | Sensor readings | `models.py`, `views.py` |
| `MaintenanceRule` | Rules CRUD | `models.py`, `views.py` |
| `MaintenanceAlert` | Alerts + actions | `models.py`, `views.py` |
| `MaintenanceWorkOrderTemplate` | Templates | `models.py`, `views.py` |

**URLs:** `/api/v1/fleet/predictive/` (18 endpoints)

---

### 13. Team Owner-Ops — `feature/extract-market-truck-domain`
**App:** `fleet_market_truck` | **Base Path:** `/api/v1/fleet/market-truck/`

| Model | Endpoints | Key Files |
|-------|-----------|-----------|
| `MarketTruckOwner` | CRUD + verify/suspend/activate | `models.py`, `views.py` |
| `MarketTruck` | CRUD + actions | `models.py`, `views.py` |
| `MarketTruckAdvance` | Advances + actions | `models.py`, `views.py` |
| `MarketTruckTripSettlement` | Settlements + actions | `models.py`, `views.py` |
| `MarketTruckPayment` | Payments + actions | `models.py`, `views.py` |
| `MarketTruckDeductionRule` | Deduction rules | `models.py`, `views.py` |

**URLs:** `/api/v1/fleet/market-truck/` (25 endpoints)

---

## 🔧 Shared Infrastructure Branches

| Branch | App | Description |
|--------|-----|-------------|
| `feature/ci-pipeline-refactor` | CI Pipeline | `.github/workflows/ci.yml` |
| `feature/cd-pipeline` | CD Pipeline | `.github/workflows/cd.yml` |
| `feature/aws-infrastructure` | AWS Infra | `aws/` (Terraform, ECS, IAM) |
| `feature/secret-management` | Secrets | `backend/config/secrets.py` |
| `feature/database-backup-restore` | Backup/Restore | `backend/config/management/commands/` |
| `feature/fleet-websocket-consumers` | WebSocket | `backend/fleet/consumers.py` |
| `feature/s3-storage-backend` | S3 Storage | `.env.example`, `settings.py`, `requirements.txt` |
| `feature/websocket-channels` | WebSocket | `asgi.py`, `settings.py`, `requirements.txt` |
| `feature/prometheus-metrics` | Metrics | `settings.py`, `urls.py`, `requirements.txt` |

---

## 🚀 Workflow Commands

```bash
# 1. Pick your feature branch
git checkout feature/extract-vehicles-domain

# 2. Work on your app ONLY
# Edit files in backend/fleet_vehicles/ only

# 3. Keep branch in sync
git fetch origin
git rebase origin/main
git push --force-with-lease

# 4. Create PR → Review → Merge to main
```

---

## ⚠️ Important Rules

1. **One team per branch** — Never work on another team's branch
2. **Zero conflicts** — Each app has isolated models/endpoints
3. **Zero migrations** — All models keep same `db_table` names
4. **Rebase often** — Sync with main daily
5. **PR required** — No direct pushes to main

---

## 📊 Quick Stats

| Metric | Value |
|--------|-------|
| **Total Apps** | 13 fleet apps + 3 original |
| **Total Models** | 138 |
| **Total Endpoints** | 250+ |
| **Active Branches** | 13 feature branches |
| **Teams** | 13 independent teams |

---

*Last Updated: 2026-11-29*  
*Generated from actual branch structure*