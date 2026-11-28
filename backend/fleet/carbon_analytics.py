from decimal import Decimal
from django.db.models import Q, Count, Sum, Avg, Max, Min, F, ExpressionWrapper, DecimalField
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Membership
from accounts.permissions import HasTenantMembership
from .models import (
    FleetVehicle, FleetTrip, TripExpenseLine, FleetTripLocationSample,
    FleetMaintenanceRecord, FleetVehicleDocument
)
from audit.models import AuditLog
from django.shortcuts import get_object_or_404
from django.db.models import Q, Count, Sum, Avg, Max, Min, F, ExpressionWrapper, DecimalField
from datetime import timedelta
from decimal import Decimal
from math import radians, cos, sin, sqrt, atan2


# =============================================================================
# CARBON & SUSTAINABILITY ANALYTICS
# =============================================================================

# Emission factors (kg CO2 per unit)
EMISSION_FACTORS = {
    "diesel": Decimal("2.68"),      # kg CO2 per liter
    "petrol": Decimal("2.31"),      # kg CO2 per liter
    "cng": Decimal("1.85"),         # kg CO2 per kg
    "lng": Decimal("1.78"),         # kg CO2 per kg
    "electric": Decimal("0.00"),    # Direct emissions (grid factor applied separately)
    "grid_electricity": Decimal("0.82"),  # kg CO2 per kWh (India grid average)
}

# Vehicle type emission multipliers (relative to diesel)
VEHICLE_EMISSION_MULTIPLIER = {
    "LIGHT": Decimal("0.6"),
    "MEDIUM": Decimal("0.8"),
    "HEAVY": Decimal("1.0"),
    "TRAILER": Decimal("1.2"),
}

# Idle emission rates (kg CO2 per hour)
IDLE_EMISSION_RATE = {
    "DIESEL": Decimal("2.5"),
    "PETROL": Decimal("2.0"),
    "CNG": Decimal("1.5"),
    "ELECTRIC": Decimal("0.05"),
}

class CarbonAnalyticsView(APIView):
    """GET /api/v1/fleet/carbon/analytics — Carbon emissions and sustainability analytics."""
    permission_classes = [HasTenantMembership]

    def get(self, request):
        tenant = request.tenant
        today = timezone.localdate()
        
        # Date range
        days = int(request.query_params.get("days", "30"))
        date_from = today - timedelta(days=days)
        date_to = today
        
        # Vehicle filter
        vehicle_id = request.query_params.get("vehicle_id")
        
        # Get trips in period
        trips = FleetTrip.objects.filter(
            tenant=tenant,
            starts_at__date__gte=date_from,
            starts_at__lte=date_to,
            status__in=["COMPLETED", "IN_PROGRESS"]
        ).select_related("vehicle", "driver")
        
        if vehicle_id:
            trips = trips.filter(vehicle_id=vehicle_id)
        
        # Calculate emissions per trip
        trip_emissions = []
        total_co2_kg = Decimal("0.00")
        total_distance_km = Decimal("0.00")
        total_fuel_liters = Decimal("0.00")
        total_idle_hours = Decimal("0.00")
        
        for trip in trips:
            vehicle = trip.vehicle
            if not vehicle:
                continue
                
            # Distance
            distance_km = Decimal("0.00")
            if trip.route_distance_m:
                distance_km = Decimal(str(trip.route_distance_m)) / Decimal("1000")
            
            # Fuel consumption from expenses
            fuel_expenses = TripExpenseLine.objects.filter(
                tenant=request.tenant, trip=trip, category="FUEL",
                status__in=["APPROVED", "SUBMITTED"]
            ).aggregate(
                total_liters=Sum("quantity_litres"),
                total_cost=Sum("amount")
            )
            
            fuel_liters = fuel_expenses["total_liters"] or Decimal("0.00")
            
            # CO2 calculation based on powertrain
            if vehicle.powertrain_type == "ELECTRIC":
                # Grid electricity emissions
                energy_kwh = Decimal("0.00")
                if trip.route_distance_m:
                    # Estimate energy consumption
                    efficiency = Decimal("0.20")  # kWh/km average
                    energy_kwh = (Decimal(str(trip.route_distance_m)) / Decimal("1000")) * efficiency
                    co2_kg = energy_kwh * EMISSION_FACTORS["grid_electricity"]
                else:
                    co2_kg = Decimal("0.00")
            else:
                # Diesel/petrol/CNG
                fuel_type = "diesel"  # Default
                if vehicle.powertrain_type == "CNG":
                    fuel_type = "cng"
                elif vehicle.powertrain_type == "PETROL":
                    fuel_type = "petrol"
                
                emission_factor = EMISSION_FACTORS.get(fuel_type, EMISSION_FACTORS["diesel"])
                co2_kg = fuel_liters * emission_factor
            
            # Idle emissions
            idle_emissions = self._calculate_idle_emissions(trip, vehicle)
            
            trip_co2 = co2_kg + idle_emissions
            total_co2_kg += trip_co2
            
            if trip.route_distance_m:
                total_distance_km += Decimal(str(trip.route_distance_m)) / Decimal("1000")
            total_fuel_liters += fuel_liters
            
            trip_emissions.append({
                "trip_id": str(trip.id),
                "trip_number": trip.trip_number,
                "vehicle_reg": vehicle.registration_number,
                "origin": trip.origin,
                "destination": trip.destination,
                "distance_km": str(distance_km.quantize(Decimal("0.01"))),
                "fuel_liters": str(fuel_liters.quantize(Decimal("0.01"))),
                "co2_kg": str(trip_co2.quantize(Decimal("0.01"))),
                "co2_per_km": str((trip_co2 / distance_km).quantize(Decimal("0.01")) if distance_km > 0 else Decimal("0.00")),
                "idle_emissions_kg": str(idle_emissions.quantize(Decimal("0.01"))),
                "powertrain": vehicle.powertrain_type,
                "started_at": trip.starts_at.isoformat() if trip.starts_at else None,
            })
        
        # Fleet summary
        total_vehicles = FleetVehicle.objects.filter(tenant=request.tenant, status="ACTIVE").count()
        electric_vehicles = FleetVehicle.objects.filter(tenant=request.tenant, powertrain_type="ELECTRIC").count()
        
        # Idle time analysis
        idle_analysis = self._analyze_idle_time(request.tenant, date_from, date_to)
        
        # Vehicle efficiency ranking
        vehicle_efficiency = self._get_vehicle_efficiency_ranking(request.tenant, date_from, date_to)
        
        # Emission trends
        emission_trends = self._get_emission_trends(request.tenant, date_from, date_to)
        
        return Response({
            "period": {
                "from": str(date_from),
                "to": str(date_to),
                "days": days,
            },
            "summary": {
                "total_co2_kg": str(total_co2_kg.quantize(Decimal("0.01"))),
                "total_distance_km": str(total_distance_km.quantize(Decimal("0.01"))),
                "total_fuel_liters": str(total_fuel_liters.quantize(Decimal("0.01"))),
                "avg_co2_per_km": str((total_co2_kg / total_distance_km).quantize(Decimal("0.01")) if total_distance_km > 0 else Decimal("0.00")),
                "total_trips": len(trip_emissions),
                "electric_vehicle_share": str((FleetVehicle.objects.filter(tenant=request.tenant, powertrain_type="ELECTRIC").count() / 
                    max(1, FleetVehicle.objects.filter(tenant=request.tenant, status="ACTIVE").count()) * 100).quantize(Decimal("0.01"))),
            },
            "idle_analysis": idle_analysis,
            "vehicle_efficiency": vehicle_efficiency,
            "emission_trends": emission_trends,
            "trip_emissions": trip_emissions[:100],  # Limit to 100 trips
        })

    def _calculate_idle_emissions(self, trip, vehicle):
        """Calculate emissions from vehicle idling."""
        if not trip.starts_at or not trip.ends_at:
            return Decimal("0.00")
        
        total_hours = (trip.ends_at - trip.starts_at).total_seconds() / 3600
        if total_hours <= 0:
            return Decimal("0.00")
        
        # Estimate idle percentage (typically 15-25% for commercial vehicles)
        # In real implementation, this would come from GPS data
        estimated_idle_pct = Decimal("0.20")  # 20% idle time
        idle_hours = Decimal(str(total_hours)) * Decimal("0.20")
        
        powertrain = vehicle.powertrain_type if vehicle else "DIESEL"
        idle_rate = IDLE_EMISSION_RATE.get(powertrain, IDLE_EMISSION_RATE["DIESEL"])
        
        return (idle_hours * idle_rate).quantize(Decimal("0.01"))

    def _analyze_idle_time(self, tenant, date_from, date_to):
        """Analyze idle time patterns across fleet."""
        from .models import FleetTripLocationSample
        
        samples = FleetTripLocationSample.objects.filter(
            tenant=tenant,
            captured_at__date__gte=date_from,
            captured_at__date__lte=date_to,
            speed_kmh__lte=5,  # Consider speed <= 5 km/h as idle
            ignition_on=True
        ).select_related("trip", "trip__vehicle")
        
        # Group by vehicle
        idle_by_vehicle = {}
        for sample in samples:
            vid = str(sample.trip.vehicle_id) if sample.trip and sample.trip.vehicle_id else "unknown"
            if vid not in idle_by_vehicle:
                idle_by_vehicle[vid] = {"count": 0, "vehicle_reg": None, "vehicle_type": None}
            idle_by_vehicle[vid]["count"] += 1
            if sample.trip and sample.trip.vehicle:
                idle_by_vehicle[vid]["vehicle_reg"] = sample.trip.vehicle.registration_number
                idle_by_vehicle[vid]["vehicle_type"] = sample.trip.vehicle.vehicle_type
        
        # Calculate idle hours (assuming 5 min per sample)
        results = []
        for vid, data in idle_by_vehicle.items():
            idle_minutes = data["count"] * 5  # 5 min per sample
            idle_hours = Decimal(str(data["count"] * 5 / 60)).quantize(Decimal("0.01"))
            
            # Estimate emissions
            co2_kg = (idle_hours * Decimal("2.5")).quantize(Decimal("0.01"))  # ~2.5 kg CO2/hr for diesel
            
            results.append({
                "vehicle_id": vid,
                "vehicle_reg": data["vehicle_reg"],
                "vehicle_type": data["vehicle_type"],
                "idle_samples": data["count"],
                "idle_hours": str(idle_hours),
                "estimated_co2_kg": str(idle_hours * Decimal("2.5")),
            })
        
        # Sort by idle hours descending
        results.sort(key=lambda x: float(x["idle_hours"]), reverse=True)
        
        total_idle_hours = sum(Decimal(r["idle_hours"]) for r in results)
        total_idle_co2 = sum(Decimal(r["estimated_co2_kg"]) for r in results)
        
        return {
            "period_days": (timezone.localdate() - date_from).days,
            "total_idle_hours": str(total_idle_hours.quantize(Decimal("0.01"))),
            "total_idle_co2_kg": str(total_idle_co2.quantize(Decimal("0.01"))),
            "vehicles_analyzed": len(results),
            "top_idle_vehicles": results[:10],
            "recommendations": [
                "Reduce idling by turning off engine during long waits",
                "Optimize route planning to minimize waiting time",
                "Train drivers on idle reduction techniques",
            ] if total_idle_hours > 100 else [],
        }

    def _get_vehicle_efficiency_ranking(self, tenant, date_from, date_to):
        """Rank vehicles by fuel/energy efficiency."""
        from .models import FleetVehicle, TripExpenseLine, FleetTrip
        
        vehicles = FleetVehicle.objects.filter(tenant=tenant, status="ACTIVE")
        rankings = []
        
        for vehicle in vehicles:
            # Get trips
            trips = FleetTrip.objects.filter(
                tenant=tenant, vehicle=vehicle,
                starts_at__date__gte=date_from,
                starts_at__lte=date_to,
                status="COMPLETED"
            )
            
            if not trips.exists():
                continue
            
            # Fuel/energy expenses
            fuel_expenses = TripExpenseLine.objects.filter(
                trip__in=trips,
                category="FUEL",
                status__in=["APPROVED", "SUBMITTED"]
            ).aggregate(
                total_liters=Sum("quantity_litres"),
                total_cost=Sum("amount"),
                total_km=Sum("odometer_km")  # This would need proper tracking
            )
            
            # Get distance from trips
            total_distance = FleetTrip.objects.filter(
                id__in=trips.values_list("id", flat=True)
            ).aggregate(total=Sum("route_distance_m"))["total"] or 0
            
            distance_km = Decimal(str(total_distance)) / Decimal("1000") if total_distance else Decimal("0")
            fuel_liters = TripExpenseLine.objects.filter(
                trip__in=trips, category="FUEL", status__in=["APPROVED", "SUBMITTED"]
            ).aggregate(Sum("quantity_litres"))["quantity_litres__sum"] or Decimal("0.00")
            
            if distance_km > 0 and fuel_liters > 0:
                efficiency_kmpl = (distance_km / fuel_liters).quantize(Decimal("0.01"))
                cost_per_km = (TripExpenseLine.objects.filter(
                    trip__in=trips, category="FUEL", status__in=["APPROVED", "SUBMITTED"]
                ).aggregate(Sum("amount"))["amount__sum"] or Decimal("0")) / distance_km
                
                # CO2 per km
                co2_per_km = Decimal("0")
                if vehicle.powertrain_type == "ELECTRIC":
                    co2_per_km = Decimal("0.082")  # ~82g/km for grid electricity
                else:
                    co2_per_km = (EMISSION_FACTORS.get("diesel", Decimal("2.68")) * fuel_liters / distance_km).quantize(Decimal("0.01")) if distance_km > 0 else Decimal("0")
                
                rankings.append({
                    "vehicle_id": str(vehicle.id),
                    "registration": vehicle.registration_number,
                    "vehicle_type": vehicle.vehicle_type,
                    "powertrain": vehicle.powertrain_type,
                    "distance_km": str(distance_km.quantize(Decimal("0.01"))),
                    "fuel_liters": str(fuel_liters.quantize(Decimal("0.01"))),
                    "efficiency_kmpl": str(efficiency_kmpl),
                    "cost_per_km": str(cost_per_km.quantize(Decimal("0.01"))),
                    "co2_per_km_kg": str(co2_per_km),
                })
        
        # Sort by CO2 per km (ascending = better)
        rankings.sort(key=lambda x: float(x["co2_per_km_kg"]))
        
        # Assign ranks
        for i, r in enumerate(rankings):
            r["rank"] = i + 1
        
        return {
            "total_vehicles_ranked": len(rankings),
            "rankings": rankings[:20],
            "worst_performers": rankings[-5:] if len(rankings) >= 5 else [],
            "best_performers": rankings[:5] if len(rankings) >= 5 else rankings,
        }

    def _get_emission_trends(self, tenant, date_from, date_to):
        """Get emission trends over time (weekly buckets)."""
        from .models import FleetTrip, TripExpenseLine, FleetVehicle
        
        # Weekly buckets
        trends = []
        current_start = date_from
        
        while current_start <= date_to:
            week_end = min(current_start + timedelta(days=6), date_to)
            
            trips = FleetTrip.objects.filter(
                tenant=tenant,
                starts_at__date__gte=current_start,
                starts_at__date__lte=week_end,
                status="COMPLETED"
            ).select_related("vehicle")
            
            week_co2 = Decimal("0.00")
            week_distance = Decimal("0.00")
            trip_count = 0
            
            for trip in trips:
                vehicle = trip.vehicle
                if not vehicle:
                    continue
                
                # Fuel for this trip
                fuel_expenses = TripExpenseLine.objects.filter(
                    trip=trip, category="FUEL",
                    status__in=["APPROVED", "SUBMITTED"]
                )
                
                fuel_liters = fuel_expenses.aggregate(Sum("quantity_litres"))["quantity_litres__sum"] or Decimal("0")
                
                if vehicle and vehicle.powertrain_type == "ELECTRIC":
                    if trip.route_distance_m:
                        distance_km = Decimal(str(trip.route_distance_m)) / Decimal("1000")
                        energy_kwh = distance_km * Decimal("0.20")  # 0.2 kWh/km
                        co2 = energy_kwh * EMISSION_FACTORS["grid_electricity"]
                    else:
                        co2 = Decimal("0")
                else:
                    co2 = fuel_liters * EMISSION_FACTORS.get("diesel", Decimal("2.68"))
                
                week_co2 += co2
                if trip.route_distance_m:
                    week_distance += Decimal(str(trip.route_distance_m)) / Decimal("1000")
                trip_count += 1
            
            trends.append({
                "week_start": str(current_start),
                "week_end": str(week_end),
                "co2_kg": str(week_co2.quantize(Decimal("0.01"))),
                "distance_km": str(week_distance.quantize(Decimal("0.01"))),
                "trips": trip_count,
                "avg_co2_per_km": str((week_co2 / week_distance).quantize(Decimal("0.01")) if week_distance > 0 else Decimal("0.00")),
            })
            
            current_start = week_end + timedelta(days=1)
        
        return trends


# =============================================================================
# GREEN ROUTING SUGGESTIONS
# =============================================================================

class GreenRoutingView(APIView):
    """POST /api/v1/fleet/carbon/green-route — Get greener routing alternatives."""
    permission_classes = [HasTenantMembership]

    def post(self, request):
        origin = request.data.get("origin")
        destination = request.data.get("destination")
        vehicle_id = request.data.get("vehicle_id")
        
        if not origin or not destination:
            return Response({"error": "origin and destination required"}, status=400)
        
        vehicle = None
        if vehicle_id:
            from .models import FleetVehicle
            vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=request.tenant), id=vehicle_id)
        
        # Get default route
        from .ai_services import RouteCostEstimateView
        route_estimator = RouteCostEstimateView()
        # This would call the route estimation service
        
        # For now, return a template response
        return Response({
            "origin": origin,
            "destination": destination,
            "vehicle_id": vehicle_id,
            "routes": [
                {
                    "type": "fastest",
                    "distance_km": 0,
                    "duration_hours": 0,
                    "estimated_co2_kg": 0,
                    "cost": 0,
                    "description": "Fastest route (reference)",
                },
                {
                    "type": "greenest",
                    "distance_km": 0,
                    "duration_hours": 0,
                    "estimated_co2_kg": 0,
                    "cost": 0,
                    "co2_savings_kg": 0,
                    "cost_difference": 0,
                    "description": "Optimized for minimum CO2 emissions",
                },
                {
                    "type": "balanced",
                    "distance_km": 0,
                    "duration_hours": 0,
                    "estimated_co2_kg": 0,
                    "cost": 0,
                    "description": "Balanced time/emissions/cost",
                },
            ],
            "recommendations": [
                "Consider electric vehicles for urban routes",
                "Avoid peak traffic hours to reduce idle emissions",
                "Plan charging stops for electric vehicles",
                "Use cruise control on highways for better efficiency",
            ],
        })