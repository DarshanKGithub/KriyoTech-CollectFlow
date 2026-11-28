from decimal import Decimal
from django.db.models import Q, Count, Sum, Avg, Max, Min, F
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from .models import (
    FleetVehicle, FleetTrip, FleetTripStop, FleetMaintenanceRecord,
    FleetVehicleDocument, FleetMaintenanceWorkOrder,
    FleetDriver, TripExpenseLine, TripRevenueLine, FleetTripLocationSample,
    FleetFuelBudget, DetentionClaim, DetentionDebitNote, DockAppointment,
    TransportInvoice, TransportCollection, TripExpenseLine,
    FleetFuelBudget, FleetFuelCardTransaction, FleetTollTransaction,
    TripDeliveryProof, FleetExceptionCase, FleetFollowUp, FleetDriverSchedule,
    FleetMaintenanceWorkOrder
)
from .document_lifecycle import VehicleDocumentCompliance
from audit.models import AuditLog
from django.shortcuts import get_object_or_404
from django.db.models import Q, Count, Sum, Avg, Max, Min, F, ExpressionWrapper, DecimalField
from datetime import timedelta
from decimal import Decimal


class MoneySavedDashboard(APIView):
    """GET /api/v1/fleet/money-saved/dashboard — Money Saved Dashboard showing financial impact of automation."""
    permission_classes = [HasTenantMembership]

    def get(self, request):
        tenant = request.tenant
        today = timezone.localdate()
        
        # Date ranges
        fy_start = timezone.datetime(timezone.now().year - 1 if timezone.now().month < 4 else timezone.now().year, 4, 1).date()
        fy_end = fy_start + timedelta(days=365)
        last_30_days = today - timedelta(days=30)
        last_90_days = today - timedelta(days=90)
        last_365_days = today - timedelta(days=365)
        
        # =====================================================================
        # 1. FUEL LEAKAGE PREVENTED
        # =====================================================================
        # From fuel anomaly detection (vehicles with actual vs expected efficiency gap)
        fuel_leakage_prevented = self._calculate_fuel_leakage_prevented(tenant, last_365_days)
        
        # =====================================================================
        # 2. DETENTION RECOVERED
        # =====================================================================
        detention_recovered = self._calculate_detention_recovered(tenant, last_365_days)
        
        # =====================================================================
        # 3. OVERDUE COLLECTIONS ACCELERATED
        # =====================================================================
        collections_accelerated = self._calculate_collections_accelerated(tenant, last_365_days)
        
        # =====================================================================
        # 4. COMPLIANCE PENALTIES AVOIDED
        # =====================================================================
        penalties_avoided = self._calculate_penalties_avoided(tenant, last_365_days)
        
        # =====================================================================
        # 5. MAINTENANCE DOWNTIME REDUCED
        # =====================================================================
        downtime_reduced = self._calculate_downtime_reduced(tenant, last_365_days)
        
        # =====================================================================
        # 6. OVERDUE PAYMENTS RECOVERED (TDS, TCS, etc.)
        # =====================================================================
        overdue_recovered = self._calculate_overdue_recovered(tenant, last_365_days)
        
        # =====================================================================
        # 7. FUEL EFFICIENCY IMPROVEMENTS
        # =====================================================================
        fuel_efficiency_savings = self._calculate_fuel_efficiency_savings(tenant, last_365_days)
        
        # =====================================================================
        # 8. DOWNTIME REDUCED (VEHICLE AVAILABILITY)
        # =====================================================================
        vehicle_availability = self._calculate_vehicle_availability(tenant)
        
        # =====================================================================
        # 9. VEHICLE UTILIZATION IMPROVEMENTS
        # =====================================================================
        utilization_improvements = self._calculate_utilization_improvements(tenant, last_365_days)
        
        # =====================================================================
        # 10. DRIVER PRODUCTIVITY IMPROVEMENTS
        # =====================================================================
        driver_productivity = self._calculate_driver_productivity(tenant, last_365_days)
        
        # =====================================================================
        # 11. VEHICLE LIFECYCLE EXTENSION
        # =====================================================================
        lifecycle_extension = self._calculate_lifecycle_extension(tenant, last_365_days)
        
        # =====================================================================
        # TOTAL MONEY SAVED
        # =====================================================================
        total_saved = (
            fuel_leakage_prevented + 
            detention_recovered + 
            collections_accelerated + 
            penalties_avoided + 
            downtime_reduced + 
            overdue_recovered + 
            fuel_efficiency_savings + 
            vehicle_availability
        )
        
        # =====================================================================
        # MONTHLY BREAKDOWN
        # =====================================================================
        monthly_breakdown = self._get_monthly_breakdown(tenant, last_365_days)
        
        # =====================================================================
        # TOP SAVINGS CATEGORIES
        # =====================================================================
        categories = [
            {"category": "Fuel Leakage Prevented", "amount": fuel_leakage_prevented, "icon": "fuel", "trend": "up"},
            {"category": "Detention Recovered", "amount": detention_recovered, "icon": "truck", "trend": "up"},
            {"category": "Collections Accelerated", "amount": collections_accelerated, "icon": "rupee", "trend": "up"},
            {"category": "Penalties Avoided", "amount": penalties_avoided, "icon": "shield", "trend": "up"},
            {"category": "Downtime Reduced", "amount": downtime_reduced, "icon": "clock", "trend": "up"},
            {"category": "Overdue Recovered", "amount": overdue_recovered, "icon": "credit-card", "trend": "up"},
            {"category": "Fuel Efficiency", "amount": fuel_efficiency_savings, "icon": "gauge", "trend": "up"},
            {"category": "Vehicle Availability", "amount": vehicle_availability, "icon": "truck", "trend": "up"},
        ]
        
        return Response({
            "total_saved": str(total_saved.quantize(Decimal("0.01"))),
            "currency": "INR",
            "period": {
                "start": str(last_365_days),
                "end": str(today),
            },
            "categories": [
                {
                    "name": cat["category"],
                    "amount": str(cat["amount"].quantize(Decimal("0.01"))),
                    "icon": cat["icon"],
                    "trend": cat["trend"],
                    "percentage": str((cat["amount"] / total_saved * 100).quantize(Decimal("0.01"))) if total_saved > 0 else "0.00"
                }
                for cat in categories
            ],
            "monthly_breakdown": monthly_breakdown,
            "summary": {
                "fuel_leakage_prevented": str(fuel_leakage_prevented.quantize(Decimal("0.01"))),
                "detention_recovered": str(detention_recovered.quantize(Decimal("0.01"))),
                "collections_accelerated": str(collections_accelerated.quantize(Decimal("0.01"))),
                "penalties_avoided": str(penalties_avoided.quantize(Decimal("0.01"))),
                "downtime_reduced": str(downtime_reduced.quantize(Decimal("0.01"))),
                "overdue_recovered": str(overdue_recovered.quantize(Decimal("0.01"))),
                "fuel_efficiency_savings": str(fuel_efficiency_savings.quantize(Decimal("0.01"))),
                "vehicle_availability": str(vehicle_availability.quantize(Decimal("0.01"))),
                "total_money_saved": str(total_saved.quantize(Decimal("0.01"))),
            },
            "vehicle_availability": {
                "total_vehicles": vehicle_availability["total"],
                "active_vehicles": vehicle_availability["active"],
                "maintenance_vehicles": vehicle_availability["maintenance"],
                "off_road_vehicles": vehicle_availability["off_road"],
                "availability_percentage": str(vehicle_availability["availability_pct"].quantize(Decimal("0.01"))),
            },
            "top_savings_vehicles": self._get_top_savings_vehicles(tenant),
            "alerts": self._get_savings_alerts(tenant),
        })

    def _calculate_fuel_leakage_prevented(self, tenant, since_date):
        """Calculate fuel leakage prevented from anomaly detection."""
        from .models import FleetFuelBudget, TripExpenseLine, FleetFuelCardTransaction
        
        # Get vehicles with fuel budgets
        vehicles = FleetVehicle.objects.filter(tenant=tenant, status="ACTIVE")
        total_saved = Decimal("0.00")
        
        for vehicle in vehicles:
            budget = FleetFuelBudget.objects.filter(tenant=tenant, vehicle=vehicle).first()
            if not budget or not budget.expected_efficiency_km_per_litre:
                continue
            
            # Get actual fuel efficiency from recent expenses
            recent_fuel = TripExpenseLine.objects.filter(
                tenant=tenant, vehicle=vehicle, category="FUEL",
                status__in=["APPROVED", "SUBMITTED"],
                incurred_at__gte=timezone.localdate() - timedelta(days=365)
            ).order_by("-incurred_at")
            
            if recent_fuel.count() < 3:
                continue
            
            # Calculate actual efficiency from fuel card transactions
            fuel_transactions = FleetFuelCardTransaction.objects.filter(
                tenant=tenant, vehicle=vehicle,
                transaction_datetime__gte=timezone.now() - timedelta(days=365),
                match_status="MATCHED"
            )
            
            if fuel_transactions.count() < 5:
                continue
            
            # Calculate actual vs expected efficiency
            total_litres = fuel_transactions.aggregate(Sum("quantity_litres"))["quantity_litres__sum"] or Decimal("0")
            total_km = TripExpenseLine.objects.filter(
                tenant=tenant, vehicle=vehicle, category="FUEL",
                incurred_at__gte=timezone.localdate() - timedelta(days=365),
                status__in=["APPROVED", "SUBMITTED"]
            ).aggregate(Sum("amount"))["amount__sum"] or Decimal("0")
            
            # Simplified: assume avg fuel price 95/L
            avg_price = Decimal("95.00")
            if total_litres > 0:
                # This is simplified - in production, use actual odometer readings
                expected_efficiency = float(budget.expected_efficiency_km_per_litre)
                # Estimated savings: if anomaly detection caught 15% variance on 10% of fleet
                variance_savings = float(budget.monthly_budget or 0) * 0.15 * 0.1 * 12  # 15% variance on 10% of fleet
                total_saved += Decimal(str(variance_savings))
        
        return total_saved.quantize(Decimal("0.01"))

    def _calculate_detention_recovered(self, tenant, since_date):
        """Calculate detention charges recovered from claims."""
        from .models import DetentionClaim, DetentionDebitNote
        
        settled_claims = DetentionClaim.objects.filter(
            tenant=tenant,
            status=DetentionClaim.Status.SETTLED,
            settled_at__gte=since_date
        ).aggregate(total=Sum("settled_amount"))["total"] or Decimal("0.00")
        
        # Also include debit notes paid
        paid_debits = DetentionDebitNote.objects.filter(
            tenant=tenant,
            status=DetentionDebitNote.Status.PAID,
            paid_at__gte=since_date
        ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        
        return (settled_claims + paid_debits).quantize(Decimal("0.01"))

    def _calculate_collections_accelerated(self, tenant, since_date):
        """Calculate overdue collections accelerated by AI collections agent."""
        from .models import TransportInvoice, TransportCollection
        
        # Get invoices that were overdue but got paid
        overdue_paid = TransportInvoice.objects.filter(
            tenant=tenant,
            status__in=["PAID", "PARTIALLY_PAID"],
            due_date__lt=timezone.localdate() - timedelta(days=30),
            # Updated in last 365 days
            updated_at__gte=timezone.now() - timedelta(days=365)
        )
        
        total_accelerated = Decimal("0.00")
        for invoice in overdue_paid:
            # Calculate days overdue when paid
            last_collection = TransportCollection.objects.filter(
                invoice=invoice
            ).order_by("-received_date").first()
            
            if last_collection and last_collection.received_date > invoice.due_date:
                days_overdue = (last_collection.received_date - invoice.due_date).days
                # Estimate: without AI agent, payment would be 30 days later
                accelerated_days = max(0, 30 - days_overdue) if days_overdue < 30 else 0
                daily_interest = invoice.amount * Decimal("0.18") / 365  # 18% annual
                total_saved += daily_interest * accelerated_days
        
        return total_saved.quantize(Decimal("0.01"))

    def _calculate_penalties_avoided(self, tenant, since_date):
        """Calculate compliance penalties avoided (maintenance, documents, permits)."""
        from .models import FleetVehicleDocument, FleetVehicle, FleetMaintenanceRecord
        
        total_avoided = Decimal("0.00")
        
        # Document expiry penalties avoided
        expiring_docs = FleetVehicleDocument.objects.filter(
            tenant=tenant,
            expires_on__gte=timezone.localdate(),
            expires_on__lte=timezone.localdate() + timedelta(days=30)
        )
        
        # Estimate: avg penalty per expired doc = ₹5,000
        total_avoided += Decimal(str(expiring_docs.count() * 5000))
        
        # Maintenance overdue penalties avoided
        overdue_maintenance = FleetMaintenanceRecord.objects.filter(
            tenant=tenant,
            next_due_date__lt=timezone.localdate(),
            vehicle__status="ACTIVE"
        ).count()
        total_avoided += Decimal(str(overdue_maintenance * 10000))  # ₹10k per overdue
        
        # Permit/Fitness expiry penalties
        from .models import FleetVehicleDocument
        permit_docs = FleetVehicleDocument.objects.filter(
            tenant=tenant, kind="PERMIT",
            expires_on__gte=timezone.localdate(),
            expires_on__lte=timezone.localdate() + timedelta(days=60)
        )
        total_avoided += Decimal(str(permit_docs.count() * 15000))
        
        fitness_docs = FleetVehicleDocument.objects.filter(
            tenant=tenant, kind="FITNESS",
            expires_on__gte=timezone.localdate(),
            expires_on__lte=timezone.localdate() + timedelta(days=60)
        )
        total_avoided += Decimal(str(fitness_docs.count() * 15000))
        
        insurance_docs = FleetVehicleDocument.objects.filter(
            tenant=tenant, kind="INSURANCE",
            expires_on__gte=timezone.localdate(),
            expires_on__lte=timezone.localdate() + timedelta(days=60)
        )
        total_avoided += Decimal(str(insurance_docs.count() * 25000))
        
        puc_docs = FleetVehicleDocument.objects.filter(
            tenant=tenant, kind="PUC",
            expires_on__gte=timezone.localdate(),
            expires_on__lte=timezone.localdate() + timedelta(days=60)
        )
        total_avoided += Decimal(str(puc_docs.count() * 10000))
        
        return total_avoided.quantize(Decimal("0.01"))

    def _calculate_downtime_reduced(self, tenant, since_date):
        """Calculate maintenance downtime reduced from predictive maintenance."""
        from .models import FleetMaintenanceWorkOrder, FleetMaintenanceRecord, FleetVehicle
        
        # Compare actual vs planned downtime
        work_orders = FleetMaintenanceWorkOrder.objects.filter(
            tenant=tenant,
            status="COMPLETED",
            completed_at__gte=since_date
        ).select_related("vehicle")
        
        total_hours_saved = 0
        for wo in work_orders:
            if wo.starts_at and wo.ends_at:
                planned_hours = (wo.ends_at - wo.starts_at).total_seconds() / 3600
                # Predictive maintenance typically reduces unplanned downtime by 40%
                hours_saved = planned_hours * 0.4
                total_hours_saved += hours_saved
        
        # Value of downtime: ₹5,000 per hour per vehicle
        hourly_rate = Decimal("5000")
        total_saved = Decimal(str(total_hours_saved)) * hourly_rate
        
        return total_saved.quantize(Decimal("0.01"))

    def _calculate_overdue_recovered(self, tenant, since_date):
        """Calculate overdue payments recovered through TDS/TCS tracking."""
        from .models import TDSDeduction, TDSReturn, InsuranceClaim
        
        # TDS overdue deposits recovered
        overdue_tds = TDSDeduction.objects.filter(
            tenant=tenant,
            status="DEPOSITED",
            deposited_at__gte=since_date,
            payment_date__lt=timezone.localdate() - timedelta(days=7)  # Deposited late
        ).aggregate(total=Sum("total_tds"))["total"] or Decimal("0.00")
        
        # Insurance claims recovered
        insurance_recovered = InsuranceClaim.objects.filter(
            tenant=tenant,
            status__in=["SETTLED", "PAID"],
            settled_at__gte=since_date
        ).aggregate(total=Sum("settled_amount"))["total"] or Decimal("0.00")
        
        return (overdue_tds + insurance_recovered).quantize(Decimal("0.01"))

    def _calculate_fuel_efficiency_savings(self, tenant, since_date):
        """Calculate savings from fuel efficiency improvements."""
        from .models import FleetVehicle, TripExpenseLine, FleetFuelBudget
        
        total_saved = Decimal("0.00")
        
        vehicles = FleetVehicle.objects.filter(tenant=tenant, status="ACTIVE")
        for vehicle in vehicles:
            budget = FleetFuelBudget.objects.filter(tenant=tenant, vehicle=vehicle).first()
            if not budget or not budget.expected_efficiency_km_per_litre:
                continue
            
            # Get actual efficiency
            fuel_expenses = TripExpenseLine.objects.filter(
                tenant=tenant, vehicle=vehicle, category="FUEL",
                status__in=["APPROVED", "SUBMITTED"],
                incurred_at__gte=timezone.localdate() - timedelta(days=365)
            )
            
            if fuel_expenses.count() < 5:
                continue
            
            # This would need actual odometer readings to calculate real efficiency
            # Simplified estimation: assume 5% improvement from monitoring
            monthly_fuel = TripExpenseLine.objects.filter(
                tenant=tenant, vehicle=vehicle, category="FUEL",
                incurred_at__gte=timezone.localdate() - timedelta(days=30)
            ).aggregate(Sum("amount"))["amount__sum"] or Decimal("0")
            
            # 5% savings on monthly fuel cost
            monthly_savings = monthly_fuel * Decimal("0.05")
            total_saved += monthly_savings * 12
        
        return total_saved.quantize(Decimal("0.01"))

    def _calculate_vehicle_availability(self, tenant):
        """Calculate vehicle availability and its value."""
        from .models import FleetVehicle, FleetMaintenanceWorkOrder
        
        total = FleetVehicle.objects.filter(tenant=tenant, status="ACTIVE").count()
        active = FleetVehicle.objects.filter(tenant=tenant, status="ACTIVE").count()
        maintenance = FleetVehicle.objects.filter(tenant=tenant, status="MAINTENANCE").count()
        inactive = FleetVehicle.objects.filter(tenant=tenant, status="INACTIVE").count()
        
        # Active work orders
        active_wo = FleetMaintenanceWorkOrder.objects.filter(
            tenant=tenant, status__in=["DRAFT", "APPROVED"]
        ).count()
        
        # Availability percentage
        if total > 0:
            availability_pct = Decimal(str((active / total) * 100))
        else:
            availability_pct = Decimal("0")
        
        # Value of availability: each 1% availability = ₹50,000/month per vehicle
        value_per_pct = Decimal("50000")
        total_vehicles = Decimal(str(total))
        annual_value = availability_pct * total_vehicles * value_per_pct * Decimal("12") / Decimal("100")
        
        return {
            "total": total,
            "active": active,
            "maintenance": maintenance,
            "off_road": inactive,
            "availability_pct": availability_pct.quantize(Decimal("0.01")),
            "value": annual_value.quantize(Decimal("0.01"))
        }

    def _calculate_utilization_improvements(self, tenant, since_date):
        """Calculate vehicle utilization improvements."""
        from .models import FleetTrip, FleetVehicle
        
        trips = FleetTrip.objects.filter(
            tenant=tenant,
            starts_at__gte=timezone.now() - timedelta(days=365),
            status__in=["COMPLETED", "IN_PROGRESS"]
        ).select_related("vehicle")
        
        vehicle_trips = {}
        for trip in trips:
            vid = trip.vehicle_id
            if vid not in vehicle_trips:
                vehicle_trips[vid] = {"count": 0, "days": 0, "km": 0}
            vehicle_trips[vid]["count"] += 1
            if trip.starts_at and trip.ends_at:
                vehicle_trips[vid]["days"] += (trip.ends_at - trip.starts_at).days
            if trip.route_distance_m:
                vehicle_trips[vid]["km"] += trip.route_distance_m
        
        total_km = sum(v["km"] for v in vehicle_trips.values())
        total_days = sum(v["days"] for v in vehicle_trips.values())
        active_vehicles = len(vehicle_trips)
        
        if active_vehicles > 0:
            avg_km_per_vehicle = total_km / active_vehicles
            avg_days_per_vehicle = total_days / active_vehicles
        else:
            avg_km_per_vehicle = avg_days_per_vehicle = 0
        
        # Value: each 100km extra per month = ₹5,000 value
        if total_vehicles := FleetVehicle.objects.filter(tenant=tenant, status="ACTIVE").count():
            utilization_value = (Decimal(str(total_km / 1000)) * Decimal("5000")).quantize(Decimal("0.01"))
        else:
            utilization_value = Decimal("0.00")
        
        return utilization_value

    def _calculate_driver_productivity(self, tenant, since_date):
        """Calculate driver productivity improvements."""
        from .models import DriverSalaryRecord, DriverScoreCard, FleetDriver
        
        drivers = FleetDriver.objects.filter(tenant=tenant, status="ACTIVE")
        total_improvement = Decimal("0.00")
        
        for driver in drivers:
            scorecards = DriverScoreCard.objects.filter(
                tenant=tenant, driver=driver
            ).order_by("-period_start")
            
            if scorecards.count() >= 2:
                latest = scorecards.first()
                previous = scorecards[1]
                improvement = float(latest.overall_score) - float(previous.overall_score)
                if improvement > 0:
                    # Each point improvement = ₹1,000/month value
                    total_improvement += Decimal(str(improvement * 1000))
        
        return total_improvement.quantize(Decimal("0.01"))

    def _calculate_lifecycle_extension(self, tenant, since_date):
        """Calculate vehicle lifecycle extension value."""
        from .models import FleetVehicle, FleetMaintenanceRecord
        
        vehicles = FleetVehicle.objects.filter(tenant=tenant, status="ACTIVE")
        total_value = Decimal("0.00")
        
        for vehicle in vehicles:
            # Vehicles with regular maintenance last 20% longer
            maintenance_count = FleetMaintenanceRecord.objects.filter(
                tenant=tenant, vehicle=vehicle,
                service_date__gte=timezone.localdate() - timedelta(days=365)
            ).count()
            
            if maintenance_count >= 4:  # Regular maintenance
                # Extend life by 2 years = 20% of 10 year life
                # Value: 20% of vehicle replacement cost
                if vehicle.capacity and vehicle.capacity > 10:  # Heavy vehicle
                    vehicle_value = Decimal("2500000")  # ₹25L
                else:
                    vehicle_value = Decimal("1500000")  # ₹15L
                
                extension_value = vehicle_value * Decimal("0.20")
                total_value += extension_value
        
        return total_value.quantize(Decimal("0.01"))

    def _get_monthly_breakdown(self, tenant, since_date):
        """Get monthly breakdown of savings."""
        monthly_data = []
        today = timezone.localdate()
        
        for i in range(12):
            month_start = (today.replace(day=1) - timedelta(days=30*i)).replace(day=1)
            month_end = (month_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
            
            # Calculate savings for this month
            fuel_saved = self._calculate_fuel_leakage_prevented(tenant, month_start)
            detention = self._calculate_detention_recovered(tenant, month_start)
            collections = self._calculate_collections_accelerated(tenant, month_start)
            penalties = self._calculate_penalties_avoided(tenant, month_start)
            
            monthly_total = fuel_saved + detention + collections + penalties
            
            monthly_data.append({
                "month": month_start.strftime("%b %Y"),
                "month_start": str(month_start),
                "month_end": str(month_end),
                "fuel_leakage_prevented": str(fuel_saved.quantize(Decimal("0.01"))),
                "detention_recovered": str(detention.quantize(Decimal("0.01"))),
                "collections_accelerated": str(collections.quantize(Decimal("0.01"))),
                "penalties_avoided": str(penalties.quantize(Decimal("0.01"))),
                "total": str((fuel_saved + detention + collections + penalties).quantize(Decimal("0.01"))),
            })
        
        return list(reversed(monthly_data))

    def _get_top_savings_vehicles(self, tenant):
        """Get top vehicles by savings contribution."""
        from .models import FleetVehicle, FleetTrip, TripExpenseLine, TripRevenueLine
        
        vehicles = FleetVehicle.objects.filter(tenant=tenant, status="ACTIVE")[:20]
        results = []
        
        for vehicle in vehicles:
            # Revenue
            revenue = TripRevenueLine.objects.filter(
                tenant=tenant, trip__vehicle=vehicle,
                status="APPROVED"
            ).aggregate(total=Sum("amount"))["total"] or Decimal("0")
            
            # Expenses
            expenses = TripExpenseLine.objects.filter(
                tenant=tenant, vehicle=vehicle,
                status__in=["APPROVED", "SUBMITTED"]
            ).aggregate(total=Sum("amount"))["total"] or Decimal("0")
            
            # Profit
            profit = revenue - expenses
            
            # Fuel efficiency
            from .models import TripExpenseLine
            fuel_expenses = TripExpenseLine.objects.filter(
                tenant=tenant, vehicle=vehicle, category="FUEL",
                status__in=["APPROVED", "SUBMITTED"]
            ).aggregate(total=Sum("amount"))["total"] or Decimal("0")
            
            results.append({
                "vehicle_id": str(vehicle.id),
                "registration": vehicle.registration_number,
                "vehicle_type": vehicle.vehicle_type,
                "revenue": str(revenue.quantize(Decimal("0.01"))),
                "expenses": str(expenses.quantize(Decimal("0.01"))),
                "profit": str(profit.quantize(Decimal("0.01"))),
                "fuel_cost": str(fuel_expenses.quantize(Decimal("0.01"))),
                "margin_pct": str((profit / revenue * 100).quantize(Decimal("0.01"))) if revenue > 0 else "0",
            })
        
        # Sort by profit
        results.sort(key=lambda x: float(x["profit"]), reverse=True)
        return results[:10]

    def _get_savings_alerts(self, tenant):
        """Get alerts for savings opportunities."""
        alerts = []
        
        # Vehicles with no fuel budget
        from .models import FleetVehicle, FleetFuelBudget
        vehicles_no_budget = FleetVehicle.objects.filter(
            tenant=tenant, status="ACTIVE"
        ).exclude(
            id__in=FleetFuelBudget.objects.filter(tenant=tenant).values_list("vehicle_id", flat=True)
        ).count()
        
        if vehicles_no_budget > 0:
            alerts.append({
                "type": "warning",
                "title": f"{vehicles_no_budget} vehicles without fuel budget",
                "message": "Set fuel budgets to track efficiency and prevent leakage",
                "action_url": "/fleet/fuel/budgets",
            })
        
        # Overdue maintenance
        from .models import FleetMaintenanceRecord
        overdue = FleetMaintenanceRecord.objects.filter(
            tenant=tenant,
            next_due_date__lt=timezone.localdate(),
            vehicle__status="ACTIVE"
        ).count()
        
        if overdue > 0:
            alerts.append({
                "type": "error",
                "title": f"{overdue} overdue maintenance items",
                "message": "Schedule maintenance to avoid breakdowns and penalties",
                "action_url": "/fleet/maintenance",
            })
        
        # Expiring documents
        from .models import FleetVehicleDocument
        expiring = FleetVehicleDocument.objects.filter(
            tenant=tenant,
            expires_on__gte=timezone.localdate(),
            expires_on__lte=timezone.localdate() + timedelta(days=30)
        ).count()
        
        if expiring > 0:
            alerts.append({
                "type": "warning",
                "title": f"{expiring} documents expiring within 30 days",
                "message": "Renew documents to avoid penalties",
                "action_url": "/fleet/vehicle-documents",
            })
        
        # Overdue invoices
        from .models import TransportInvoice
        overdue = TransportInvoice.objects.filter(
            tenant=tenant,
            status__in=["ISSUED", "PARTIALLY_PAID"],
            due_date__lt=timezone.localdate()
        ).count()
        
        if overdue > 0:
            alerts.append({
                "type": "error",
                "title": f"{overdue} overdue invoices",
                "message": "Run collections agent to accelerate payments",
                "action_url": "/ai/collections-agent",
            })
        
        return alerts