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
from datetime import timedelta


class DynamicPricingEngine:
    """Dynamic freight pricing engine using multiple factors"""
    
    BASE_MARGIN_PERCENT = Decimal("15.0")  # 15% base margin
    FUEL_SURCHARGE_RATE = Decimal("0.15")  # 15% of fuel cost
    CONGESTION_MULTIPLIER = Decimal("1.2")  # 20% increase during peak
    CAPACITY_TIGHT_MULTIPLIER = Decimal("1.25")  # 25% increase when capacity tight
    CAPACITY_LOOSE_MULTIPLIER = Decimal("0.9")  # 10% decrease when loose
    
    def __init__(self, tenant):
        self.tenant = tenant
    
    def calculate_fuel_surcharge(self, distance_km, vehicle_type, fuel_price_per_liter=None):
        """Calculate fuel surcharge based on distance and vehicle fuel consumption"""
        if fuel_price_per_liter is None:
            fuel_price_per_liter = Decimal("95.0")  # Default diesel price INR
        
        # Average fuel consumption by vehicle type (km per liter)
        consumption_rates = {
            "light": Decimal("8.0"),
            "medium": Decimal("5.0"),
            "heavy": Decimal("3.5"),
            "trailer": Decimal("3.0"),
            "electric": Decimal("0.0"),  # No fuel cost
        }
        
        consumption = consumption_rates.get(vehicle_type, Decimal("5.0"))
        if consumption == 0:
            return Decimal("0.0")
        
        fuel_needed = Decimal(str(distance_km)) / consumption
        fuel_cost = fuel_needed * fuel_price_per_liter
        surcharge = fuel_cost * self.FUEL_SURCHARGE_RATE
        
        return surcharge.quantize(Decimal("0.01"))
    
    def calculate_congestion_factor(self, origin, destination, departure_time=None):
        """Calculate congestion multiplier based on route and time"""
        if departure_time is None:
            departure_time = timezone.now()
        
        hour = departure_time.hour
        is_peak = (7 <= hour <= 10) or (17 <= hour <= 20)
        
        # Major metro routes have higher congestion
        metro_cities = ["Mumbai", "Delhi", "Bangalore", "Chennai", "Kolkata", "Hyderabad", "Pune", "Ahmedabad"]
        origin_metro = any(city.lower() in origin.lower() for city in metro_cities)
        dest_metro = any(city.lower() in destination.lower() for city in metro_cities)
        
        if is_peak and (origin_metro or dest_metro):
            return self.CONGESTION_MULTIPLIER
        elif is_peak:
            return Decimal("1.1")
        elif origin_metro or dest_metro:
            return Decimal("1.05")
        
        return Decimal("1.0")
    
    def calculate_capacity_factor(self, origin, destination, vehicle_type):
        """Calculate capacity tightness factor for a lane"""
        # Query recent trips on this lane to determine capacity
        recent_trips = FleetTrip.objects.filter(
            tenant=self.tenant,
            status__in=["completed", "in_progress"],
            created_at__gte=timezone.now() - timedelta(days=30)
        )
        
        # Filter by similar routes (simplified - in production use geospatial)
        lane_trips = recent_trips.filter(
            Q(origin_location__icontains=origin) | Q(destination_location__icontains=destination)
        )
        
        total_trips = lane_trips.count()
        available_vehicles = FleetVehicle.objects.filter(
            tenant=self.tenant,
            vehicle_type=vehicle_type,
            status="available"
        ).count()
        
        if available_vehicles == 0:
            return self.CAPACITY_TIGHT_MULTIPLIER
        
        utilization = total_trips / max(available_vehicles * 10, 1)  # Assume 10 trips/month per vehicle
        
        if utilization > 0.8:
            return self.CAPACITY_TIGHT_MULTIPLIER
        elif utilization < 0.3:
            return self.CAPACITY_LOOSE_MULTIPLIER
        
        return Decimal("1.0")
    
    def calculate_base_rate(self, distance_km, vehicle_type, weight_tonnes=None):
        """Calculate base rate per km based on vehicle type and weight"""
        base_rates_per_km = {
            "light": Decimal("35.0"),
            "medium": Decimal("55.0"),
            "heavy": Decimal("85.0"),
            "trailer": Decimal("120.0"),
            "electric": Decimal("45.0"),  # Lower operating cost
        }
        
        base_rate = base_rates_per_km.get(vehicle_type, Decimal("55.0"))
        
        # Adjust for weight if provided
        if weight_tonnes and weight_tonnes > 0:
            weight_factor = min(Decimal(str(weight_tonnes)) / Decimal("10.0"), Decimal("2.0"))
            base_rate = base_rate * (Decimal("1.0") + weight_factor * Decimal("0.1"))
        
        total_base = base_rate * Decimal(str(distance_km))
        return total_base.quantize(Decimal("0.01"))
    
    def calculate_recommended_rate(self, origin, destination, distance_km, vehicle_type, 
                                   weight_tonnes=None, departure_time=None, fuel_price=None):
        """Calculate complete recommended rate with all factors"""
        base_rate = self.calculate_base_rate(distance_km, vehicle_type, weight_tonnes)
        fuel_surcharge = self.calculate_fuel_surcharge(distance_km, vehicle_type, fuel_price)
        congestion_factor = self.calculate_congestion_factor(origin, destination, departure_time)
        capacity_factor = self.calculate_capacity_factor(origin, destination, vehicle_type)
        
        # Apply multipliers
        subtotal = base_rate + fuel_surcharge
        adjusted = subtotal * congestion_factor * capacity_factor
        
        # Add margin
        margin = adjusted * (self.BASE_MARGIN_PERCENT / Decimal("100"))
        final_rate = adjusted + margin
        
        # Calculate min/max range
        min_rate = final_rate * Decimal("0.9")
        max_rate = final_rate * Decimal("1.15")
        
        return {
            "base_rate": base_rate,
            "fuel_surcharge": fuel_surcharge,
            "congestion_factor": congestion_factor,
            "capacity_factor": capacity_factor,
            "margin_percent": self.BASE_MARGIN_PERCENT,
            "recommended_rate": final_rate.quantize(Decimal("0.01")),
            "min_rate": min_rate.quantize(Decimal("0.01")),
            "max_rate": max_rate.quantize(Decimal("0.01")),
            "breakdown": {
                "base_rate": str(base_rate),
                "fuel_surcharge": str(fuel_surcharge),
                "congestion_multiplier": str(congestion_factor),
                "capacity_multiplier": str(capacity_factor),
                "margin_amount": str(margin.quantize(Decimal("0.01"))),
            }
        }
    
    def get_lane_analytics(self, origin, destination, days=90):
        """Get historical pricing analytics for a lane"""
        trips = FleetTrip.objects.filter(
            tenant=self.tenant,
            status="completed",
            created_at__gte=timezone.now() - timedelta(days=days)
        ).filter(
            Q(origin_location__icontains=origin) | Q(destination_location__icontains=destination)
        )
        
        if not trips.exists():
            return None
        
        expenses = TripExpenseLine.objects.filter(
            trip__in=trips,
            category="freight"
        )
        
        avg_revenue = trips.aggregate(avg=Avg("revenue"))["avg"] or Decimal("0")
        avg_cost = expenses.aggregate(avg=Avg("amount"))["avg"] or Decimal("0")
        avg_margin = ((avg_revenue - avg_cost) / avg_revenue * Decimal("100")) if avg_revenue > 0 else Decimal("0")
        
        return {
            "lane": f"{origin} - {destination}",
            "total_trips": trips.count(),
            "avg_revenue": avg_revenue.quantize(Decimal("0.01")),
            "avg_cost": avg_cost.quantize(Decimal("0.01")),
            "avg_margin_percent": avg_margin.quantize(Decimal("0.01")),
            "revenue_range": {
                "min": trips.aggregate(min=Min("revenue"))["min"] or Decimal("0"),
                "max": trips.aggregate(max=Max("revenue"))["max"] or Decimal("0"),
            },
            "cost_range": {
                "min": expenses.aggregate(min=Min("amount"))["min"] or Decimal("0"),
                "max": expenses.aggregate(max=Max("amount"))["max"] or Decimal("0"),
            },
        }


class DynamicPricingView(APIView):
    permission_classes = [HasTenantMembership]
    
    def post(self, request):
        """Get dynamic pricing recommendation for a route"""
        tenant = request.tenant
        engine = DynamicPricingEngine(tenant)
        
        origin = request.data.get("origin")
        destination = request.data.get("destination")
        distance_km = request.data.get("distance_km")
        vehicle_type = request.data.get("vehicle_type", "medium")
        weight_tonnes = request.data.get("weight_tonnes")
        departure_time = request.data.get("departure_time")
        fuel_price = request.data.get("fuel_price_per_liter")
        
        if not all([origin, destination, distance_km]):
            return Response(
                {"error": "origin, destination, and distance_km are required"},
                status=400
            )
        
        try:
            distance_km = Decimal(str(distance_km))
            if weight_tonnes:
                weight_tonnes = Decimal(str(weight_tonnes))
            if fuel_price:
                fuel_price = Decimal(str(fuel_price))
            if departure_time:
                departure_time = timezone.datetime.fromisoformat(departure_time.replace('Z', '+00:00'))
        except (ValueError, TypeError):
            return Response({"error": "Invalid numeric values"}, status=400)
        
        pricing = engine.calculate_recommended_rate(
            origin=origin,
            destination=destination,
            distance_km=distance_km,
            vehicle_type=vehicle_type,
            weight_tonnes=weight_tonnes,
            departure_time=departure_time,
            fuel_price=fuel_price
        )
        
        # Add lane analytics
        lane_analytics = engine.get_lane_analytics(origin, destination)
        if lane_analytics:
            pricing["lane_analytics"] = lane_analytics
        
        # Log audit
        AuditLog.objects.create(
            tenant=tenant,
            user=request.user,
            action="dynamic_pricing_calculated",
            resource_type="pricing",
            resource_id=f"{origin}-{destination}",
            metadata={
                "origin": origin,
                "destination": destination,
                "distance_km": float(distance_km),
                "vehicle_type": vehicle_type,
                "recommended_rate": str(pricing["recommended_rate"]),
            }
        )
        
        return Response(pricing)
    
    def get(self, request):
        """Get pricing templates/rules"""
        tenant = request.tenant
        
        # Return default pricing configuration
        config = {
            "base_margin_percent": str(DynamicPricingEngine.BASE_MARGIN_PERCENT),
            "fuel_surcharge_rate": str(DynamicPricingEngine.FUEL_SURCHARGE_RATE),
            "congestion_multiplier": str(DynamicPricingEngine.CONGESTION_MULTIPLIER),
            "capacity_tight_multiplier": str(DynamicPricingEngine.CAPACITY_TIGHT_MULTIPLIER),
            "capacity_loose_multiplier": str(DynamicPricingEngine.CAPACITY_LOOSE_MULTIPLIER),
            "base_rates_per_km": {
                "light": "35.0",
                "medium": "55.0",
                "heavy": "85.0",
                "trailer": "120.0",
                "electric": "45.0",
            },
            "fuel_consumption_kmpl": {
                "light": "8.0",
                "medium": "5.0",
                "heavy": "3.5",
                "trailer": "3.0",
                "electric": "0.0",
            }
        }
        
        return Response(config)


class LanePricingAnalyticsView(APIView):
    permission_classes = [HasTenantMembership]
    
    def get(self, request):
        """Get pricing analytics for all lanes"""
        tenant = request.tenant
        engine = DynamicPricingEngine(tenant)
        
        # Get unique lanes from recent trips
        recent_trips = FleetTrip.objects.filter(
            tenant=tenant,
            status="completed",
            created_at__gte=timezone.now() - timedelta(days=90)
        ).values("origin_location", "destination_location").distinct()[:50]
        
        lane_analytics = []
        for trip in recent_trips:
            origin = trip["origin_location"]
            destination = trip["destination_location"]
            analytics = engine.get_lane_analytics(origin, destination)
            if analytics:
                lane_analytics.append(analytics)
        
        # Sort by total trips descending
        lane_analytics.sort(key=lambda x: x["total_trips"], reverse=True)
        
        return Response({
            "lanes": lane_analytics,
            "summary": {
                "total_lanes": len(lane_analytics),
                "avg_margin": sum(l["avg_margin_percent"] for l in lane_analytics) / len(lane_analytics) if lane_analytics else 0,
            }
        })


class PricingSimulationView(APIView):
    permission_classes = [HasTenantMembership]
    
    def post(self, request):
        """Simulate pricing under different scenarios"""
        tenant = request.tenant
        engine = DynamicPricingEngine(tenant)
        
        origin = request.data.get("origin")
        destination = request.data.get("destination")
        distance_km = request.data.get("distance_km")
        vehicle_type = request.data.get("vehicle_type", "medium")
        
        if not all([origin, destination, distance_km]):
            return Response(
                {"error": "origin, destination, and distance_km are required"},
                status=400
            )
        
        distance_km = Decimal(str(distance_km))
        
        scenarios = {
            "current": engine.calculate_recommended_rate(
                origin, destination, distance_km, vehicle_type,
                departure_time=timezone.now()
            ),
            "peak_hours": engine.calculate_recommended_rate(
                origin, destination, distance_km, vehicle_type,
                departure_time=timezone.now().replace(hour=8, minute=0)
            ),
            "off_peak": engine.calculate_recommended_rate(
                origin, destination, distance_km, vehicle_type,
                departure_time=timezone.now().replace(hour=14, minute=0)
            ),
            "high_fuel": engine.calculate_recommended_rate(
                origin, destination, distance_km, vehicle_type,
                fuel_price=Decimal("110.0")
            ),
            "low_fuel": engine.calculate_recommended_rate(
                origin, destination, distance_km, vehicle_type,
                fuel_price=Decimal("85.0")
            ),
            "capacity_tight": engine.calculate_recommended_rate(
                origin, destination, distance_km, vehicle_type
            ),
        }
        
        # Manually adjust capacity factor for simulation
        scenarios["capacity_tight"]["capacity_factor"] = str(engine.CAPACITY_TIGHT_MULTIPLIER)
        scenarios["capacity_loose"] = engine.calculate_recommended_rate(
            origin, destination, distance_km, vehicle_type
        )
        scenarios["capacity_loose"]["capacity_factor"] = str(engine.CAPACITY_LOOSE_MULTIPLIER)
        
        return Response({
            "base_params": {
                "origin": origin,
                "destination": destination,
                "distance_km": float(distance_km),
                "vehicle_type": vehicle_type,
            },
            "scenarios": scenarios,
        })