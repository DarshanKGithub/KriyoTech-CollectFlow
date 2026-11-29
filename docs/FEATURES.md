# KriyoPay Feature Inventory & Roadmap

**Last Updated:** 2026-11-27  
**Total Features:** 120+  
**Modules:** 13 Major Modules  
**Owner:** Product Team  
**Next Release Target:** 2026-Q4  

---

## 📋 Feature Summary by Module

| Module | Features Count | Status |
|--------|---------------|--------|
| **Fleet Management (Core)** | 27 | ✅ GA |
| **Tyre Lifecycle & Retreading** | 6 | ✅ GA |
| **Workshop & Inventory** | 6 | ✅ GA |
| **Incidents & SOS** | 6 | 🟡 Beta |
| **Driver Scorecards & Safety** | 7 | 🟡 Beta |
| **WhatsApp Bot** | 5 | 🟡 Beta |
| **AI Services** | 7 | 🟡 Beta |
| **Banking & Payments** | 10 | 🟡 Beta |
| **Compliance & Compliance Automation** | 6 | ✅ GA |
| **Finance & Invoicing** | 12 | ✅ GA |
| **Operations & Operations Tools** | 15 | ✅ GA |
| **Admin & Platform** | 8 | ✅ GA |
| **P0/P1 Roadmap (New)** | 22 | 🔴 Planned |
| **Total** | **127** | **100%** |

---

## 📊 Implementation Status

| Status | Definition | Count | Percentage |
|--------|------------|-------|------------|
| **GA** | Production-ready, tested, generally available | 62 | 49% |
| **Beta** | Functional, limited testing, feedback collection | 28 | 22% |
| **Backend Only** | API complete, UI pending | 18 | 14% |
| **Planned** | Designed, not yet implemented | 25 | 20% |
| **Total** | | **127** | **100%** |

---

## 🚛 Fleet Management (Core) - 27 Features [GA]

| # | Feature Key | Name | Category | Status | Owner | Target Release | Pricing Tier | Integration Deps | Description |
|---|------------|------|----------|--------|-------|----------------|--------------|------------------|-------------|
| 1 | `fleet_management` | Fleet Management | Fleet | GA | Fleet Team | 2026-Q1 | All Tiers | None | Core fleet operations - vehicles, trips, dispatch |
| 2 | `fleet_fuel` | Fuel Management | Fleet | GA | Fleet Team | 2026-Q1 | Professional+ | Fuel Card APIs | Fuel card integration, consumption tracking, cost analysis |
| 3 | `fleet_maintenance` | Maintenance Management | Fleet | GA | Fleet Team | 2026-Q1 | Professional+ | Workshop APIs | Work orders, schedules, service history |
| 4 | `fleet_dispatch` | Dispatch Planning | Fleet | GA | Fleet Team | 2026-Q1 | Professional+ | Maps APIs | Route optimization, driver scheduling, trip planning |
| 5 | `fleet_documents` | Document Management | Fleet | GA | Fleet Team | 2026-Q1 | All Tiers | Storage APIs | Lorry receipts, PODs, e-way bills storage |
| 6 | `fleet_fastag` | FASTag Management | Fleet | GA | Fleet Team | 2026-Q1 | Professional+ | FASTag APIs | FASTag reconciliation, toll tracking |
| 6 | `fleet_reports` | Fleet Reports | Fleet | GA | Fleet Team | 2026-Q1 | All Tiers | BI Tools | Operational reports, KPIs, dashboards |
| 7 | `fleet_live_tracking` | Live Vehicle Tracking | Fleet | GA | Fleet Team | 2026-Q1 | Professional+ | GPS/Traccar | GPS tracking, geofencing, ETA |
| 7 | `fleet_customer_portal` | Customer Portal | Fleet | GA | Fleet Team | 2026-Q2 | Professional+ | None | Shipment tracking for customers |
| 8 | `fleet_vendor_portal` | Vendor Portal | Fleet | GA | Fleet Team | 2026-Q2 | Professional+ | Vendor APIs | Vendor self-service, invoice submission |
| 8 | `fleet_exceptions` | Exception Management | Fleet | GA | Fleet Team | 2026-Q2 | Professional+ | None | Discrepancy handling, resolution workflows |
| 9 | `fleet_follow_ups` | Follow-up Management | Fleet | GA | Fleet Team | 2026-Q2 | Professional+ | WhatsApp/Email | Automated follow-ups, escalations |
| 9 | `fleet_customer_notifications` | Customer Notifications | Fleet | GA | Fleet Team | 2026-Q2 | Professional+ | WhatsApp/Email/SMS | WhatsApp/Email/SMS notifications |
| 10 | `fleet_maintenance_work_orders` | Maintenance Work Orders | Fleet | GA | Fleet Team | 2026-Q2 | Professional+ | Workshop APIs | Work order creation, assignment, tracking |
| 10 | `fleet_docks` | Dock Management | Fleet | GA | Fleet Team | 2026-Q2 | Professional+ | Geofence APIs | Dock scheduling, detention tracking |
| 11 | `fleet_geofences` | Geofence Management | Fleet | GA | Fleet Team | 2026-Q2 | Professional+ | Maps APIs | Geofence creation, alerts, reporting |
| 11 | `fleet_gps_devices` | GPS Device Management | Fleet | GA | Fleet Team | 2026-Q2 | Professional+ | Traccar/Providers | Device registration, monitoring |
| 12 | `fleet_traccar` | Traccar Integration | Fleet | GA | Fleet Team | 2026-Q2 | Professional+ | Traccar | Traccar GPS platform integration |
| 12 | `fleet_revenue_leakage` | Revenue Leakage Detection | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | None | Revenue leak detection, alerts |
| 12 | `fleet_customer_invoices` | Customer Invoicing | Fleet | GA | Fleet Team | 2026-Q2 | Professional+ | Invoice APIs | Customer invoice generation, management |
| 13 | `fleet_collection_accounts` | Collection Accounts | Fleet | GA | Fleet Team | 2026-Q2 | Professional+ | Payment APIs | Payment collection tracking |
| 13 | `fleet_ar_automation` | AR Automation | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | Payment/Comms | Automated receivables, reminders |
| 14 | `fleet_driver_salaries` | Driver Salary Management | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | Payroll APIs | Salary policies, settlements, payments |
| 14 | `fleet_fuel_explanations` | Fuel Cost Explanations | Fleet | GA | Fleet Team | 2026-Q2 | Professional+ | AI Services | AI-powered fuel cost analysis |
| 15 | `fleet_vehicle_lifecycle` | Vehicle Lifecycle States | Fleet | Planned | Fleet Team | 2026-Q3 | Enterprise | None | Onboarding, active, repair, idle, sold, scrapped, transferred |
| 15 | `fleet_asset_cost_allocation` | Asset-Level Cost Allocation | Fleet | Planned | Fleet Team | 2026-Q3 | Enterprise | Finance APIs | Depreciation, insurance, permits, tyres, repairs, financing per trip |
| 16 | `fleet_downtime_cost_tracking` | Downtime Cost Tracking | Fleet | Planned | Fleet Team | 2026-Q3 | Enterprise | Trip APIs | Idle days, breakdown days, revenue lost per vehicle |
| 16 | `fleet_rbac` | Multi-Tenant RBAC | Fleet | Planned | Platform Team | 2026-Q3 | Enterprise | Auth System | Owner, dispatcher, accountant, workshop, driver, vendor, customer |

---

## 🔧 Tyre Lifecycle & Retreading - 6 Features [GA]

| # | Feature Key | Name | Category | Status | Owner | Target Release | Pricing Tier | Integration Deps | Description |
|---|------------|------|----------|--------|-------|----------------|--------------|------------------|-------------|
| 26 | `tyre_management` | Tyre Management | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | Fleet APIs | Serial tracking, position assignment, tread depth monitoring |
| 27 | `tyre_rotation` | Tyre Rotation Tracking | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | Fleet APIs | Rotation schedules, patterns, history |
| 28 | `tyre_retread` | Tyre Retreading | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | Vendor APIs | Retread cycles, costs, warranty tracking |
| 28 | `tyre_analytics` | Tyre Cost Analytics | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | Analytics | Cost-per-km by brand/model, retread ROI |
| 29 | `tyre_rotation_schedules` | Rotation Schedules | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | Fleet APIs | Automated rotation scheduling by vehicle type |
| 29 | `tyre_position_tracking` | Position Tracking | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | Fleet APIs | Axle position tracking (FL, FR, RLO, RLI, RRO, RRI) |
| 30 | `tyre_fuel_indent` | Fuel Indent Workflow | Fleet | Planned | Fleet Team | 2026-Q3 | Enterprise | Fuel Card APIs | Driver requests fuel, dispatcher approves, transaction matched |
| 30 | `tyre_warranty_claims` | Tyre Warranty Claims | Fleet | Planned | Fleet Team | 2026-Q3 | Enterprise | Vendor APIs | Claim eligibility, vendor, status, credit notes, replacement cost |
| 31 | `tyre_retread_decision` | Retread vs Replace Decision | Fleet | Planned | Fleet Team | 2026-Q3 | Enterprise | AI Services | Recommend retread vs replace using tread depth, repairs, age, casing history |

---

## 🏭 Workshop & Inventory - 6 Features [GA]

| # | Feature Key | Name | Category | Status | Owner | Target Release | Pricing Tier | Integration Deps | Description |
|---|------------|------|----------|--------|-------|----------------|--------------|------------------|-------------|
| 31 | `workshop_management` | Workshop Management | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | None | Multi-workshop setup, locations, contacts |
| 32 | `spare_parts_inventory` | Spare Parts Inventory | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | Fleet APIs | Parts master, categories, compatibility |
| 33 | `stock_alerts` | Stock Alerts & Reordering | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | Alerting | Low stock alerts, auto-reorder, critical parts |
| 34 | `stock_movements` | Stock Movements Tracking | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | Fleet APIs | Receipts, issues, transfers, adjustments |
| 35 | `workshop_stocks` | Workshop Stock Levels | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | Fleet APIs | Per-workshop stock levels, reservations |
| 36 | `inventory_export` | Inventory Export | Fleet | GA | Fleet Team | 2026-Q2 | Enterprise | Export APIs | CSV export of inventory data |

---

## 🚨 Incidents & SOS - 6 Features [Beta]

| # | Feature Key | Name | Category | Status | Owner | Target Release | Pricing Tier | Integration Deps | Description |
|---|------------|------|----------|--------|-------|----------------|--------------|------------------|-------------|
| 37 | `incident_management` | Incident & SOS Management | Fleet | Beta | Fleet Team | 2026-Q2 | Enterprise | Maps/WhatsApp | Accident, breakdown, flat tyre, fuel empty logging |
| 38 | `roadside_assistance` | Roadside Assistance Vendors | Fleet | Beta | Fleet Team | 2026-Q2 | Enterprise | Vendor APIs | Vendor empanelment, auto-dispatch, SLA tracking |
| 39 | `incident_timeline` | Incident Timeline & Attachments | Fleet | Beta | Fleet Team | 2026-Q2 | Enterprise | Storage/WhatsApp | Photo uploads, timeline, resolution tracking |
| 40 | `nearby_vendors` | Nearby Roadside Vendors | Fleet | Beta | Fleet Team | 2026-Q3 | Enterprise | Maps/Vendor APIs | GPS-based vendor discovery, service matching |
| 41 | `incident_analytics` | Incident Analytics | Fleet | Beta | Fleet Team | 2026-Q3 | Enterprise | Analytics | Incident trends, root cause analysis, costs |
| 42 | `detention_demurrage` | Detention & Demurrage Automation | Fleet | Planned | Fleet Team | 2026-Q3 | Enterprise | Geofence/Trip APIs | Auto-calculate from gate-in/out, geofence, SLA; generate debit notes |

---

## 👨‍💼 Driver Scorecards & Safety - 7 Features [Beta]

| # | Feature Key | Name | Category | Status | Owner | Target Release | Pricing Tier | Integration Deps | Description |
|---|------------|------|----------|--------|-------|----------------|--------------|------------------|-------------|
| 42 | `driver_scorecards` | Driver Scorecards | Fleet | Beta | Fleet Team | 2026-Q2 | Enterprise | Trip/Fuel/Safety APIs | Monthly/quarterly scorecards, safety, fuel, on-time |
| 43 | `driver_safety_events` | Safety Events | Fleet | Beta | Fleet Team | 2026-Q2 | Enterprise | Telematics APIs | Harsh braking, acceleration, overspeeding, fatigue (9 types) |
| 44 | `driver_bonuses` | Driver Bonuses & Incentives | Fleet | Beta | Fleet Team | 2026-Q2 | Enterprise | Payroll/Finance | Bonus calculation, approval, payment workflow |
| 44 | `driver_analytics` | Driver Analytics & Rankings | Fleet | Beta | Fleet Team | 2026-Q2 | Enterprise | Analytics | Leaderboards, safety leaders, fuel efficiency leaders |
| 45 | `driver_safety_event_types` | Safety Event Types | Fleet | Beta | Fleet Team | 2026-Q2 | Enterprise | Telematics | 9 event types: harsh braking, acceleration, overspeeding, etc. |
| 46 | `driver_scorecard_periods` | Scorecard Periods | Fleet | Beta | Fleet Team | 2026-Q2 | Enterprise | None | Weekly, Monthly, Quarterly, Yearly periods |
| 47 | `driver_roster` | Driver Availability & Roster | Fleet | Planned | Fleet Team | 2026-Q3 | Enterprise | HR/License APIs | Licences, medicals, rest periods, availability, replacement driver |

---

## 💬 WhatsApp Bot - 5 Features [Beta]

| # | Feature Key | Name | Category | Status | Owner | Target Release | Pricing Tier | Integration Deps | Description |
|---|------------|------|----------|--------|-------|----------------|--------------|------------------|-------------|
| 48 | `whatsapp_bot_driver` | WhatsApp Bot for Drivers | Fleet | Beta | Comms Team | 2026-Q2 | Enterprise | WhatsApp API | START TRIP, fuel bills, toll receipts, location, POD |
| 48 | `whatsapp_bot_vendor` | WhatsApp Bot for Vendors | Fleet | Beta | Comms Team | 2026-Q2 | Enterprise | WhatsApp API | Invoice status, payment tracking, queries |
| 49 | `whatsapp_bot_customer` | WhatsApp Bot for Customers | Fleet | Beta | Comms Team | 2026-Q2 | Enterprise | WhatsApp API | LR tracking, shipment tracking, shipment links |
| 50 | `whatsapp_webhook` | WhatsApp Webhook Handler | Fleet | Beta | Comms Team | 2026-Q2 | Enterprise | Meta Webhook | Meta webhook verification, message routing |
| 51 | `whatsapp_templates` | WhatsApp Message Templates | Fleet | Beta | Comms Team | 2026-Q2 | Enterprise | Template API | Pre-approved templates for notifications |
| 52 | `whatsapp_workflows` | WhatsApp-Native Workflows | Fleet | Planned | Comms Team | 2026-Q3 | Enterprise | WhatsApp Interactive | Approve payout, upload POD, acknowledge incident, confirm trip via WhatsApp |

---

## 🤖 AI Services - 7 Features [Beta]

| # | Feature Key | Name | Category | Status | Owner | Target Release | Pricing Tier | Integration Deps | Description |
|---|------------|------|----------|--------|-------|----------------|--------------|------------------|-------------|
| 52 | `ai_route_estimator` | AI Route Cost Estimator | Fleet | Beta | AI Team | 2026-Q2 | Enterprise | Maps/Fuel/Toll APIs | Distance calc, fuel/toll/driver/maintenance costs, rate suggestions |
| 53 | `ai_fuel_anomaly` | AI Fuel Theft & Anomaly Detection | Fleet | Beta | AI Team | 2026-Q2 | Enterprise | Fuel/Trip APIs | Mileage variance, rate anomalies, odometer tampering, theft patterns |
| 54 | `ai_copilot` | Natural Language Operations Copilot | Fleet | Beta | AI Team | 2026-Q2 | Enterprise | All Modules | NL queries for vehicles, drivers, trips, fuel, approvals, financials |
| 55 | `ai_route_comparison` | Quote Comparison | Fleet | Beta | AI Team | 2026-Q3 | Enterprise | External APIs | External quote vs AI estimate comparison |
| 56 | `ai_fuel_theft_detector` | Fuel Theft Detector | Fleet | Beta | AI Team | 2026-Q3 | Enterprise | Fuel/Trip APIs | Multi-vehicle analysis, weekly patterns, theft detection |
| 57 | `ai_dispatch_copilot` | AI Dispatch Copilot | Fleet | Planned | AI Team | 2026-Q3 | Enterprise | All Fleet APIs | Recommend best driver-vehicle-load combo (cost, ETA, compliance, hours, SLA) |
| 58 | `ai_collections_agent` | AI Collections Agent | Fleet | Planned | AI Team | 2026-Q3 | Enterprise | Finance/Comms | Identify high-risk receivables, draft WhatsApp/email follow-ups, propose escalation |
| 58 | `ai_exception_resolver` | AI Exception Resolver | Fleet | Planned | AI Team | 2026-Q3 | Enterprise | All Fleet APIs | Suggest cause of fuel variance, route deviation, invoice mismatch, detention |
| 59 | `ai_document_extraction` | AI Document Extraction | Fleet | Planned | AI Team | 2026-Q3 | Enterprise | OCR/AI Models | Extract LR, invoice, e-way bill, RC, insurance, permit with confidence |
| 59 | `ai_pricing_assistant` | AI Pricing Assistant | Fleet | Planned | AI Team | 2026-Q3 | Enterprise | Historical/Market | Recommend quote using lane profitability, fuel/toll, vehicle availability, terms |

---

## 🏦 Banking & Payments - 10 Features [Beta]

| # | Feature Key | Name | Category | Status | Owner | Target Release | Pricing Tier | Integration Deps | Description |
|---|------------|------|----------|--------|-------|----------------|--------------|------------------|-------------|
| 60 | `bank_payouts` | Direct Bank Payouts | Finance | Beta | Finance Team | 2026-Q2 | Enterprise | RazorpayX/ICICI CIB | NEFT/RTGS/IMPS/UPI direct from corporate account |
| 61 | `fastag_reconciliation` | FASTag Reconciliation | Finance | Beta | Finance Team | 2026-Q2 | Enterprise | ICICI/IDFC/Paytm API | Auto-sync, trip matching, route deviation detection |
| 62 | `fuel_card_integration` | Fuel Card API Integration | Finance | Beta | Finance Team | 2026-Q2 | Enterprise | HPCL/IOCL/BPCL APIs | Real-time fuel data, fraud elimination |
| 63 | `upi_virtual_accounts` | Dynamic UPI Virtual Accounts | Finance | Beta | Finance Team | 2026-Q2 | Enterprise | UPI/Razorpay | Per-invoice QR, VPA, payment links, auto-reconciliation |
| 64 | `trip_expense_wallet` | Trip Expense Wallet & Controls | Planned | Finance Team | 2026-Q3 | Enterprise | Wallet APIs | Fund fuel/FASTag/advances, set limits, approval rules, auto-post to trip |
| 65 | `bank_payout_processing` | Payout Processing | Finance | Beta | Finance Team | 2026-Q2 | Enterprise | Payout APIs | Batch payouts, status tracking, webhook handling |
| 66 | `payout_status_check` | Payout Status Monitoring | Finance | Beta | Finance Team | 2026-Q2 | Enterprise | Bank APIs | Real-time status check, reconciliation |
| 67 | `bulk_payout_processing` | Bulk Payout Processing | Finance | Beta | Finance Team | 2026-Q2 | Enterprise | Payout APIs | Batch payout execution, status reporting |
| 68 | `payout_reconciliation` | Payout Reconciliation | Finance | Beta | Finance Team | 2026-Q2 | Enterprise | Bank Statement APIs | Bank statement matching, settlement |
| 69 | `epod_workflow` | e-POD + Proof-of-Delivery Workflow | Planned | Fleet Team | 2026-Q3 | Enterprise | WhatsApp/Storage | Driver uploads POD, geo-stamp, customer e-sign, triggers invoice/AR |

---

## 📋 Compliance & Compliance Automation - 6 Features [GA]

| # | Feature Key | Name | Category | Status | Owner | Target Release | Pricing Tier | Integration Deps | Description |
|---|------------|------|----------|--------|-------|----------------|--------------|------------------|-------------|
| 70 | `eway_bill` | E-Way Bill Generation | Fleet | GA | Compliance Team | 2026-Q1 | Professional+ | NIC GSP API | NIC GSP API, Part A/B, auto-distance, expiry alerts |
| 71 | `eway_bill_trip_linkage` | E-Way Bill–Trip Linkage | Planned | Compliance Team | 2026-Q3 | Professional+ | Trip APIs | Generate/update/extend/cancel/close from trip; validate vehicle/route/GSTIN/expiry |
| 72 | `einvoice` | E-Invoice (IRN) Generation | Finance | GA | Compliance Team | 2026-Q1 | Professional+ | IRP API | IRP integration, IRN, QR code, cancellation |
| 73 | `gstr2b_matcher` | GSTR-2B ITC Matcher | Finance | GA | Compliance Team | 2026-Q1 | Professional+ | GSP API | Monthly auto-fetch, invoice matching, ITC risk |
| 74 | `vahan_sarathi` | VAHAN & SARATHI Verification | Fleet | GA | Compliance Team | 2026-Q2 | Enterprise | VAHAN/SARATHI APIs | RC details, road tax, permits, driver license |
| 75 | `compliance_dashboard` | Compliance Dashboard | Fleet | GA | Compliance Team | 2026-Q2 | Professional+ | All Compliance APIs | Unified view of all compliance status |
| 76 | `compliance_alerts` | Compliance Alerts | Fleet | GA | Compliance Team | 2026-Q2 | Professional+ | Alerting | Automated alerts for expiries, mismatches |
| 77 | `tds_gst_reconciliation` | TDS/GST Reconciliation | Planned | Finance Team | 2026-Q3 | Enterprise | GSTN/TDS APIs | TDS on transporter payments, GST on freight, GST reconciliation |

---

## 💰 Finance & Invoicing - 12 Features [GA]

| # | Feature Key | Name | Category | Status | Owner | Target Release | Pricing Tier | Integration Deps | Description |
|---|------------|------|----------|--------|-------|----------------|--------------|------------------|-------------|
| 77 | `invoices` | Invoice Management | Finance | GA | Finance Team | 2026-Q1 | All Tiers | None | Invoice creation, matching, exceptions, approvals |
| 78 | `vendor_management` | Vendor Management | Finance | GA | Finance Team | 2026-Q1 | All Tiers | GSTN APIs | Vendor master, GSTIN validation, portal |
| 79 | `procurement` | Procurement & PO/GRN | Finance | GA | Finance Team | 2026-Q1 | Professional+ | Vendor/PO APIs | Purchase orders, GRNs, 3-way matching |
| 80 | `payments` | Payment Processing | Finance | GA | Finance Team | 2026-Q1 | Professional+ | Razorpay/Banks | Payment register, payouts, Razorpay integration |
| 81 | `bank_reconciliation` | Bank Reconciliation | Finance | GA | Finance Team | 2026-Q1 | Professional+ | Bank APIs | Statement import, auto-matching, suggestions |
| 82 | `approvals` | Approval Workflows | Finance | GA | Finance Team | 2026-Q1 | Professional+ | Rules Engine | Multi-level, delegation, SLA, escalation |
| 83 | `approvals_delegation` | Approval Delegation | Operations | GA | Ops Team | 2026-Q2 | Enterprise | Rules Engine | Delegate authority, date ranges, conditions |
| 84 | `credit_debit_notes` | Credit/Debit Notes | Finance | GA | Finance Team | 2026-Q2 | Enterprise | Invoice/Finance APIs | CN/DN creation, approval, adjustment |
| 85 | `financial_notes` | Financial Notes | Finance | GA | Finance Team | 2026-Q2 | Enterprise | Finance APIs | Credit/debit notes with approval workflow |
| 86 | `exports` | Data Exports | Operations | GA | Ops Team | 2026-Q2 | All Tiers | Export APIs | CSV/Excel exports with filters |
| 87 | `tally_export` | Tally Export | Finance | GA | Finance Team | 2026-Q2 | Professional+ | Tally API | Tally-compatible export format |
| 88 | `razorpay_integration` | Razorpay Integration | Finance | GA | Finance Team | 2026-Q1 | Professional+ | Razorpay API | Payment links, webhooks, settlements |
| 89 | `freight_rate_contracts` | Freight Rate Contracts | Planned | Finance Team | 2026-Q3 | Enterprise | Contract APIs | Lane/customer/vehicle-wise, fuel surcharge, detention terms, auto-apply |
| 90 | `customer_credit_control` | Customer Credit Control | Planned | Finance Team | 2026-Q3 | Enterprise | Finance/Comms | Credit limit, ageing, promises, collection queue, dunning |

---

## ⚙️ Operations & Tools - 15 Features [GA]

| # | Feature Key | Name | Category | Status | Owner | Target Release | Pricing Tier | Integration Deps | Description |
|---|------------|------|----------|--------|-------|----------------|--------------|------------------|-------------|
| 89 | `approvals` | Approval Workflows | Operations | GA | Ops Team | 2026-Q1 | Professional+ | Rules Engine | Multi-level, delegation, SLA, escalation |
| 90 | `approvals_delegation` | Approval Delegation | Operations | GA | Ops Team | 2026-Q2 | Enterprise | Rules Engine | Delegate authority, date ranges, conditions |
| 91 | `analytics` | Analytics & Reports | Operations | GA | Ops Team | 2026-Q1 | All Tiers | BI Tools | Dashboards, KPIs, custom reports |
| 92 | `vendor_portal` | Vendor Portal | Operations | GA | Ops Team | 2026-Q2 | Professional+ | Vendor APIs | Supplier self-service, invoice status |
| 92 | `ai_review` | AI Invoice Review | Operations | GA | AI Team | 2026-Q2 | Professional+ | AI Models | AI-powered extraction, confidence scoring |
| 93 | `bank_reconciliation` | Bank Reconciliation | Finance | GA | Finance Team | 2026-Q1 | Professional+ | Bank APIs | Auto-matching, exception handling |
| 93 | `approvals_rules` | Approval Rules | Operations | GA | Ops Team | 2026-Q2 | Enterprise | Rules Engine | Amount-based, category-based rules |
| 94 | `exports` | Data Exports | Operations | GA | Ops Team | 2026-Q2 | All Tiers | Export APIs | CSV/Excel exports with filters |
| 95 | `audit` | Audit Logs | Operations | GA | Platform Team | 2026-Q1 | All Tiers | None | Immutable audit trails, search |
| 95 | `notifications` | Notifications | Operations | GA | Comms Team | 2026-Q2 | All Tiers | Email/WhatsApp/SMS | In-app, email, WhatsApp notifications |
| 96 | `communications` | Communications | Operations | GA | Comms Team | 2026-Q2 | All Tiers | Template APIs | WhatsApp, email, SMS templates |
| 96 | `phase3` | Phase 3 Features | Operations | GA | Ops Team | 2026-Q2 | Enterprise | Various | Advanced operational features |
| 97 | `erp` | ERP Integrations | Operations | GA | Integrations Team | 2026-Q2 | Enterprise | Tally/SAP/Custom | Tally, SAP, custom ERP connectors |
| 97 | `settlements` | Settlements | Finance | GA | Finance Team | 2026-Q2 | Enterprise | Finance APIs | Driver/vendor settlements, reconciliation |
| 98 | `whitelabel` | White Label Configuration | Admin | GA | Platform Team | 2026-Q2 | Enterprise | DNS/SSL/Branding | Branding, domains, SSL, custom SMTP |
| 99 | `predictive_maintenance` | Predictive Maintenance | Planned | Fleet/AI Team | 2026-Q3 | Enterprise | AI/Telematics | Odometer, fuel, fault codes, service history → predict failures |
| 100 | `load_truck_marketplace` | Load/Truck Marketplace | Planned | Product Team | 2026-Q4 | Enterprise | Marketplace APIs | Shippers post loads, verified fleets accept, rate discovery, escrow payment |
| 101 | `cold_chain_monitoring` | Cold-Chain Monitoring | Planned | Fleet/AI Team | 2026-Q4 | Enterprise | IoT Sensors | Temp/humidity sensors, excursion alerts, delivery proof, compliance |

---

## 🏢 Admin & Platform - 8 Features [GA]

| # | Feature Key | Name | Category | Status | Owner | Target Release | Pricing Tier | Integration Deps | Description |
|---|------------|------|----------|--------|-------|----------------|--------------|------------------|-------------|
| 99 | `admin_console` | Admin Console | Admin | GA | Platform Team | 2026-Q1 | Enterprise | All Platform APIs | Platform admin dashboard, tenant management |
| 100 | `feature_management` | Feature Management | Admin | GA | Platform Team | 2026-Q1 | Enterprise | Feature System | Feature catalog, plan entitlements, overrides |
| 101 | `plan_management` | Plan Management | Admin | GA | Platform Team | 2026-Q1 | Enterprise | Billing/Feature | Pricing, features, limits, trial config |
| 102 | `tenant_management` | Tenant Management | Admin | GA | Platform Team | 2026-Q1 | Enterprise | All Tenant APIs | Onboarding, lifecycle, entitlements |
| 103 | `billing_management` | Billing Management | Admin | GA | Finance Team | 2026-Q1 | Enterprise | Billing/Payments | Invoices, payments, subscriptions, dunning |
| 104 | `audit_logs` | Admin Audit Logs | Admin | GA | Platform Team | 2026-Q1 | Enterprise | Audit System | Platform-level audit trails |
| 105 | `white_label` | White Label Config | Admin | GA | Platform Team | 2026-Q2 | Enterprise | DNS/SSL/Branding | Branding, domains, SSL, custom SMTP |
| 106 | `platform_analytics` | Platform Analytics | Admin | GA | Platform Team | 2026-Q2 | Enterprise | Analytics DB | MRR, churn, usage, adoption metrics |

---

## 🚀 P0/P1/P2 Roadmap Features (New Additions)

| Priority | Feature Key | Name | Category | Status | Owner | Target Release | Pricing Tier | Description |
|----------|------------|------|----------|--------|-------|----------------|--------------|----------------|
| **P0** | `trip_profitability` | Trip Profitability Engine | Fleet | Planned | Fleet/Finance | 2026-Q3 | Enterprise | Revenue, fuel, tolls, driver cost, detention, maintenance, margin per trip/vehicle/customer |
| **P0** | `trip_expense_wallet` | Trip Expense Wallet & Controls | Finance | Planned | Finance Team | 2026-Q3 | Enterprise | Fund fuel cards, FASTag, driver advances, roadside expenses from wallet; limits, approval rules, auto-post |
| **P0** | `epod_workflow` | e-POD + Proof-of-Delivery Workflow | Fleet | Planned | Fleet Team | 2026-Q3 | Enterprise | Driver uploads POD, geo-stamp, customer e-sign, triggers invoice/AR |
| **P0** | `eway_bill_trip_linkage` | E-Way Bill–Trip Linkage | Fleet | Planned | Compliance Team | 2026-Q3 | Professional+ | Generate, update, extend, cancel, close e-way bills from trip; validate vehicle/route/GSTIN/expiry |
| **P1** | `predictive_maintenance` | Predictive Maintenance | Fleet | Planned | Fleet/AI Team | 2026-Q3 | Enterprise | Odometer, fuel, fault codes, service history, usage patterns → predict failures |
| **P1** | `driver_roster` | Driver Availability & Roster | Fleet | Planned | Fleet Team | 2026-Q3 | Enterprise | Licences, medicals, rest periods, availability, assigned vehicles, replacement driver |
| **P1** | `detention_demurrage` | Detention & Demurrage Automation | Fleet | Planned | Fleet Team | 2026-Q3 | Enterprise | Auto-calculate from gate-in/out, geofence, SLA; generate debit notes/claims |
| **P1** | `load_truck_marketplace` | Load/Truck Marketplace | Fleet | Planned | Product Team | 2026-Q4 | Enterprise | Shippers post loads, verified fleets accept, rate discovery, escrow payment |
| **P1** | `cold_chain_monitoring` | Cold-Chain Monitoring | Fleet | Planned | Fleet/AI Team | 2026-Q4 | Enterprise | Temp/humidity sensors, excursion alerts, delivery proof, compliance reports |
| **P2** | `ev_fleet_module` | EV Fleet Module | Fleet | Planned | Fleet/AI Team | 2027-Q1 | Enterprise | Charging sessions, range planning, energy cost/km, battery health, charger availability |
| **P2** | `insurance_claims` | Insurance & Claims Workspace | Fleet | Planned | Fleet/Finance | 2027-Q1 | Enterprise | Policy renewals, claim intake, photos, FIR, surveyor status, repair estimates, settlement tracking |
| **P2** | `ev_fleet_module` | EV Fleet Module | Fleet | Planned | Fleet/AI Team | 2027-Q1 | Enterprise | Charging sessions, range planning, energy cost/km, battery health, charger availability |
| **P2** | `insurance_claims` | Insurance & Claims Workspace | Fleet | Planned | Fleet/Finance | 2027-Q1 | Enterprise | Policy renewals, claim intake, photos, FIR, surveyor status, repair estimates, settlement tracking |

---

## 📊 Feature Matrix by Plan

| Feature Category | Starter | Professional | Enterprise |
|-----------------|---------|-------------|------------|
| **Core Fleet** | ✅ | ✅ | ✅ |
| **Fuel Management** | ❌ | ✅ | ✅ |
| **Maintenance** | ❌ | ✅ | ✅ |
| **Dispatch** | ❌ | ✅ | ✅ |
| **Documents** | ✅ | ✅ | ✅ |
| **FASTag** | ❌ | ✅ | ✅ |
| **Reports** | ❌ | ✅ | ✅ |
| **Tyre Lifecycle** | ❌ | ❌ | ✅ |
| **Workshop/Inventory** | ❌ | ❌ | ✅ |
| **Incidents/SOS** | ❌ | ❌ | ✅ |
| **Driver Scorecards** | ❌ | ❌ | ✅ |
| **WhatsApp Bot** | ❌ | ❌ | ✅ |
| **AI Services** | ❌ | ❌ | ✅ |
| **Banking/Payouts** | ❌ | ❌ | ✅ |
| **Compliance** | ❌ | ❌ | ✅ |
| **Advanced Finance** | ❌ | ✅ | ✅ |
| **Approvals/Workflow** | ❌ | ✅ | ✅ |
| **White Label** | ❌ | ❌ | ✅ |
| **P0 Features** | ❌ | ❌ | ✅ |
| **P1 Features** | ❌ | ❌ | ✅ |
| **P2 Features** | ❌ | ❌ | ✅ |

---

## 🔗 Related Documentation

- [API Specification](./API_SPEC.md)
- [Database Schema](./DATA_MODEL.md)
- [Architecture Overview](./Architecture.md)
- [Deployment Guide](./DEPLOYMENT.md)
- [Testing Plan](./TEST_PLAN.md)

---

*Generated from codebase analysis and product roadmap. Feature keys match database `Feature.key` values. Status: GA=Generally Available, Beta=Limited release, Backend Only=API complete/UI pending, Planned=Designed not implemented.*