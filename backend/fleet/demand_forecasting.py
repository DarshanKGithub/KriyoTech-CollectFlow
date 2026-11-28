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
from datetime import timedelta, date
from collections import defaultdict
import calendar
import statistics


class DemandForecastingEngine:
    """Demand forecasting for volume prediction by customer/lane/season"""
    
    def __init__(self, tenant):
        self.tenant = tenant
    
    def get_historical_data(self, days=365, customer_id=None, lane=None, vehicle_type=None):
        """Get historical trip data for forecasting"""
        queryset = FleetTrip.objects.filter(
            tenant=self.tenant,
            status="completed",
            created_at__gte=timezone.now() - timedelta(days=days)
        )
        
        if customer_id:
            queryset = queryset.filter(customer_id=customer_id)
        if lane:
            origin, destination = lane.split("-", 1) if "-" in lane else (lane, "")
            queryset = queryset.filter(
                Q(origin_location__icontains=origin.strip()) |
                Q(destination_location__icontains=destination.strip())
            )
        if vehicle_type:
            queryset = queryset.filter(vehicle__vehicle_type=vehicle_type)
        
        return queryset.select_related("vehicle", "customer", "driver").order_by("created_at")
    
    def aggregate_by_period(self, trips, period="month"):
        """Aggregate trips by time period"""
        aggregated = defaultdict(lambda: {
            "trips": 0,
            "revenue": Decimal("0"),
            "distance": Decimal("0"),
            "weight": Decimal("0"),
        })
        
        for trip in trips:
            dt = trip.created_at
            if period == "week":
                key = f"{dt.year}-W{dt.isocalendar()[1]:02d}"
            elif period == "month":
                key = f"{dt.year}-{dt.month:02d}"
            elif period == "quarter":
                quarter = (dt.month - 1) // 3 + 1
                key = f"{dt.year}-Q{quarter}"
            else:  # day
                key = dt.strftime("%Y-%m-%d")
            
            aggregated[key]["trips"] += 1
            aggregated[key]["revenue"] += trip.revenue or Decimal("0")
            aggregated[key]["distance"] += trip.distance_km or Decimal("0")
            aggregated[key]["weight"] += trip.weight_tonnes or Decimal("0")
        
        return dict(sorted(aggregated.items()))
    
    def calculate_seasonal_indices(self, monthly_data, years=3):
        """Calculate seasonal indices for each month"""
        if len(monthly_data) < 12:
            return {i: Decimal("1.0") for i in range(1, 13)}
        
        # Group by month across years
        month_values = defaultdict(list)
        for key, value in monthly_data.items():
            year, month = map(int, key.split("-"))
            month_values[month].append(float(value["trips"]))
        
        # Calculate average for each month
        month_averages = {}
        for month in range(1, 13):
            values = month_values.get(month, [])
            month_averages[month] = statistics.mean(values) if values else 0
        
        # Calculate overall average
        all_values = [v for vals in month_values.values() for v in vals]
        overall_avg = statistics.mean(all_values) if all_values else 1
        
        # Calculate seasonal indices
        indices = {}
        for month in range(1, 13):
            if overall_avg > 0:
                indices[month] = Decimal(str(month_averages[month] / overall_avg)).quantize(Decimal("0.01"))
            else:
                indices[month] = Decimal("1.0")
        
        return indices
    
    def forecast_trend(self, historical_data, periods_ahead=6):
        """Simple linear trend forecast"""
        if len(historical_data) < 3:
            # Not enough data, return flat forecast
            last_value = list(historical_data.values())[-1]["trips"] if historical_data else 0
            return [last_value] * periods_ahead
        
        # Simple linear regression
        values = [v["trips"] for v in historical_data.values()]
        n = len(values)
        x = list(range(n))
        
        x_mean = sum(x) / n
        y_mean = sum(values) / n
        
        numerator = sum((x[i] - x_mean) * (values[i] - y_mean) for i in range(n))
        denominator = sum((x[i] - x_mean) ** 2 for i in range(n))
        
        if denominator == 0:
            slope = 0
        else:
            slope = numerator / denominator
        
        intercept = y_mean - slope * x_mean
        
        # Forecast future periods
        forecast = []
        for i in range(periods_ahead):
            next_x = n + i
            predicted = max(0, intercept + slope * next_x)
            forecast.append(round(predicted))
        
        return forecast
    
    def forecast_with_seasonality(self, historical_data, periods_ahead=6):
        """Forecast with trend and seasonality"""
        monthly_data = self.aggregate_by_period(
            [type('obj', (object,), {'created_at': timezone.datetime.strptime(k, "%Y-%m"), 
                                     'revenue': v['revenue'], 'distance_km': v['distance'],
                                     'weight_tonnes': v['weight'], 'trips': v['trips']})() 
             for k, v in historical_data.items()], "month"
        ) if historical_data else {}
        
        if not monthly_data:
            return [0] * periods_ahead
        
        # Get seasonal indices
        seasonal_indices = self.calculate_seasonal_indices(monthly_data)
        
        # Deseasonalize data
        deseasonalized = {}
        for key, value in monthly_data.items():
            year, month = map(int, key.split("-"))
            deseasonalized[key] = {
                "trips": value["trips"] / float(seasonal_indices[month]) if seasonal_indices[month] > 0 else value["trips"]
            }
        
        # Forecast trend on deseasonalized data
        trend_forecast = self.forecast_trend(deseasonalized, periods_ahead)
        
        # Reapply seasonality
        last_date = max(timezone.datetime.strptime(k, "%Y-%m") for k in monthly_data.keys())
        forecast = []
        for i, trend_val in enumerate(trend_forecast):
            future_month = (last_date.month + i) % 12 or 12
            seasonal_factor = float(seasonal_indices[future_month])
            forecast.append(round(max(0, trend_val * seasonal_factor)))
        
        return forecast
    
    def predict_customer_demand(self, customer_id, periods_ahead=6):
        """Predict demand for a specific customer"""
        trips = self.get_historical_data(days=365, customer_id=customer_id)
        monthly_data = self.aggregate_by_period(trips, "month")
        
        forecast = self.forecast_with_seasonality(monthly_data, periods_ahead)
        
        # Get customer info
        from accounts.models import User
        customer = User.objects.filter(id=customer_id, tenant=self.tenant).first()
        
        return {
            "customer_id": customer_id,
            "customer_name": customer.get_full_name() if customer else "Unknown",
            "historical_months": len(monthly_data),
            "avg_monthly_trips": sum(v["trips"] for v in monthly_data.values()) / len(monthly_data) if monthly_data else 0,
            "forecast": forecast,
            "confidence": "medium" if len(monthly_data) >= 6 else "low",
        }
    
    def predict_lane_demand(self, origin, destination, periods_ahead=6):
        """Predict demand for a specific lane"""
        trips = self.get_historical_data(days=365, lane=f"{origin}-{destination}")
        monthly_data = self.aggregate_by_period(trips, "month")
        
        forecast = self.forecast_with_seasonality(monthly_data, periods_ahead)
        
        return {
            "lane": f"{origin} - {destination}",
            "historical_months": len(monthly_data),
            "avg_monthly_trips": sum(v["trips"] for v in monthly_data.values()) / len(monthly_data) if monthly_data else 0,
            "avg_monthly_revenue": sum(v["revenue"] for v in monthly_data.values()) / len(monthly_data) if monthly_data else 0,
            "forecast": forecast,
            "confidence": "medium" if len(monthly_data) >= 6 else "low",
        }
    
    def predict_fleet_demand(self, periods_ahead=6):
        """Predict overall fleet demand and capacity needs"""
        trips = self.get_historical_data(days=365)
        monthly_data = self.aggregate_by_period(trips, "month")
        
        forecast = self.forecast_with_seasonality(monthly_data, periods_ahead)
        
        # Current fleet capacity
        total_vehicles = FleetVehicle.objects.filter(tenant=self.tenant, status__in=["active", "available"]).count()
        avg_trips_per_vehicle = sum(v["trips"] for v in monthly_data.values()) / len(monthly_data) / max(total_vehicles, 1) if monthly_data else 0
        
        # Capacity planning
        capacity_needed = []
        for predicted_trips in forecast:
            vehicles_needed = max(1, round(predicted_trips / max(avg_trips_per_vehicle, 1)))
            capacity_needed.append({
                "predicted_trips": predicted_trips,
                "vehicles_needed": vehicles_needed,
                "current_vehicles": total_vehicles,
                "gap": vehicles_needed - total_vehicles,
            })
        
        return {
            "total_vehicles": total_vehicles,
            "avg_trips_per_vehicle_per_month": round(avg_trips_per_vehicle, 1),
            "forecast": forecast,
            "capacity_plan": capacity_needed,
            "recommendations": self._generate_capacity_recommendations(capacity_needed),
        }
    
    def _generate_capacity_recommendations(self, capacity_plan):
        """Generate capacity planning recommendations"""
        recommendations = []
        max_gap = max(c["gap"] for c in capacity_plan) if capacity_plan else 0
        
        if max_gap > 2:
            recommendations.append({
                "type": "urgent",
                "message": f"Need {max_gap} additional vehicles in peak month. Consider hiring market trucks.",
                "action": "hire_market_trucks"
            })
        elif max_gap > 0:
            recommendations.append({
                "type": "warning",
                "message": f"Capacity gap of {max_gap} vehicles expected. Plan for additional capacity.",
                "action": "plan_capacity"
            })
        else:
            recommendations.append({
                "type": "info",
                "message": "Current fleet capacity is sufficient for forecasted demand.",
                "action": "maintain"
            })
        
        # Check for seasonal patterns
        peak_months = [i for i, c in enumerate(capacity_plan) if c["gap"] > 0]
        if peak_months:
            recommendations.append({
                "type": "info",
                "message": f"Peak demand months: {[m+1 for m in peak_months]}. Consider seasonal hiring.",
                "action": "seasonal_hiring"
            })
        
        return recommendations
    
    def get_top_customers_by_volume(self, limit=10, days=90):
        """Get top customers by trip volume"""
        trips = FleetTrip.objects.filter(
            tenant=self.tenant,
            status="completed",
            created_at__gte=timezone.now() - timedelta(days=days)
        ).values("customer_id").annotate(
            trip_count=Count("id"),
            total_revenue=Sum("revenue"),
            avg_revenue=Avg("revenue")
        ).order_by("-trip_count")[:limit]
        
        from accounts.models import User
        customer_ids = [t["customer_id"] for t in trips if t["customer_id"]]
        customers = User.objects.filter(id__in=customer_ids, tenant=self.tenant).in_bulk()
        
        result = []
        for t in trips:
            customer = customers.get(t["customer_id"])
            result.append({
                "customer_id": t["customer_id"],
                "customer_name": customer.get_full_name() if customer else "Unknown",
                "trip_count": t["trip_count"],
                "total_revenue": t["total_revenue"] or Decimal("0"),
                "avg_revenue": t["avg_revenue"] or Decimal("0"),
            })
        
        return result
    
    def get_top_lanes_by_volume(self, limit=10, days=90):
        """Get top lanes by trip volume"""
        trips = FleetTrip.objects.filter(
            tenant=self.tenant,
            status="completed",
            created_at__gte=timezone.now() - timedelta(days=days)
        ).values("origin_location", "destination_location").annotate(
            trip_count=Count("id"),
            total_revenue=Sum("revenue"),
            avg_distance=Avg("distance_km")
        ).order_by("-trip_count")[:limit]
        
        return [{
            "lane": f"{t['origin_location']} - {t['destination_location']}",
            "origin": t["origin_location"],
            "destination": t["destination_location"],
            "trip_count": t["trip_count"],
            "total_revenue": t["total_revenue"] or Decimal("0"),
            "avg_distance": t["avg_distance"] or Decimal("0"),
        } for t in trips]


class DemandForecastView(APIView):
    permission_classes = [HasTenantMembership]
    
    def get(self, request):
        """Get demand forecast overview"""
        tenant = request.tenant
        engine = DemandForecastingEngine(tenant)
        
        periods = int(request.query_params.get("periods", 6))
        forecast_type = request.query_params.get("type", "fleet")
        
        if forecast_type == "fleet":
            result = engine.predict_fleet_demand(periods_ahead=periods)
        elif forecast_type == "customers":
            top_customers = engine.get_top_customers_by_volume(limit=10)
            forecasts = []
            for c in top_customers[:5]:  # Limit to top 5 for performance
                forecasts.append(engine.predict_customer_demand(c["customer_id"], periods_ahead=periods))
            result = {"customer_forecasts": forecasts}
        elif forecast_type == "lanes":
            top_lanes = engine.get_top_lanes_by_volume(limit=10)
            forecasts = []
            for lane in top_lanes[:5]:
                forecasts.append(engine.predict_lane_demand(lane["origin"], lane["destination"], periods_ahead=periods))
            result = {"lane_forecasts": forecasts}
        else:
            return Response({"error": "Invalid forecast type"}, status=400)
        
        return Response(result)
    
    def post(self, request):
        """Get specific demand forecast"""
        tenant = request.tenant
        engine = DemandForecastingEngine(tenant)
        
        forecast_type = request.data.get("forecast_type")
        periods = int(request.data.get("periods", 6))
        
        if forecast_type == "customer":
            customer_id = request.data.get("customer_id")
            if not customer_id:
                return Response({"error": "customer_id required"}, status=400)
            result = engine.predict_customer_demand(customer_id, periods_ahead=periods)
        
        elif forecast_type == "lane":
            origin = request.data.get("origin")
            destination = request.data.get("destination")
            if not origin or not destination:
                return Response({"error": "origin and destination required"}, status=400)
            result = engine.predict_lane_demand(origin, destination, periods_ahead=periods)
        
        elif forecast_type == "fleet":
            result = engine.predict_fleet_demand(periods_ahead=periods)
        
        else:
            return Response({"error": "Invalid forecast_type"}, status=400)
        
        # Log audit
        AuditLog.objects.create(
            tenant=tenant,
            user=request.user,
            action="demand_forecast_generated",
            resource_type="forecast",
            resource_id=forecast_type,
            metadata={
                "forecast_type": forecast_type,
                "periods": periods,
            }
        )
        
        return Response(result)


class CapacityPlanningView(APIView):
    permission_classes = [HasTenantMembership]
    
    def get(self, request):
        """Get capacity planning recommendations"""
        tenant = request.tenant
        engine = DemandForecastingEngine(tenant)
        
        periods = int(request.query_params.get("periods", 6))
        result = engine.predict_fleet_demand(periods_ahead=periods)
        
        # Add vehicle utilization details
        vehicles = FleetVehicle.objects.filter(
            tenant=tenant, status__in=["active", "available"]
        ).values("id", "registration_number", "vehicle_type", "status")
        
        # Calculate utilization per vehicle
        recent_trips = FleetTrip.objects.filter(
            tenant=tenant,
            status="completed",
            created_at__gte=timezone.now() - timedelta(days=30)
        )
        
        vehicle_utilization = {}
        for trip in recent_trips:
            vid = trip.vehicle_id
            if vid not in vehicle_utilization:
                vehicle_utilization[vid] = {"trips": 0, "distance": 0, "revenue": 0}
            vehicle_utilization[vid]["trips"] += 1
            vehicle_utilization[vid]["distance"] += float(trip.distance_km or 0)
            vehicle_utilization[vid]["revenue"] += float(trip.revenue or 0)
        
        result["vehicle_utilization"] = vehicle_utilization
        result["underutilized_vehicles"] = [
            {"vehicle_id": vid, **data} for vid, data in vehicle_utilization.items() 
            if data["trips"] < 5
        ]
        
        return Response(result)


class SeasonalDemandView(APIView):
    permission_classes = [HasTenantMembership]
    
    def get(self, request):
        """Get seasonal demand patterns"""
        tenant = request.tenant
        engine = DemandForecastingEngine(tenant)
        
        trips = engine.get_historical_data(days=730)  # 2 years for seasonality
        monthly_data = engine.aggregate_by_period(trips, "month")
        
        if not monthly_data:
            return Response({"error": "Insufficient historical data"}, status=400)
        
        seasonal_indices = engine.calculate_seasonal_indices(monthly_data)
        
        # Format for frontend
        months = [
            "Jan", "Feb", "Mar", "Apr", "May", "Jun",
            "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
        ]
        
        seasonal_pattern = []
        for i, month in enumerate(months, 1):
            avg_trips = 0
            month_data = [v for k, v in monthly_data.items() if k.endswith(f"-{i:02d}")]
            if month_data:
                avg_trips = sum(v["trips"] for v in month_data) / len(month_data)
            
            seasonal_pattern.append({
                "month": month,
                "month_number": i,
                "avg_trips": round(avg_trips, 1),
                "seasonal_index": float(seasonal_indices[i]),
                "is_peak": seasonal_indices[i] > Decimal("1.1"),
                "is_low": seasonal_indices[i] < Decimal("0.9"),
            })
        
        # Year-over-year comparison
        current_year = timezone.now().year
        yoy_data = {}
        for year in [current_year - 1, current_year]:
            year_data = {k: v for k, v in monthly_data.items() if k.startswith(str(year))}
            if year_data:
                yoy_data[str(year)] = {
                    "total_trips": sum(v["trips"] for v in year_data.values()),
                    "total_revenue": sum(v["revenue"] for v in year_data.values()),
                    "avg_monthly_trips": sum(v["trips"] for v in year_data.values()) / len(year_data),
                }
        
        return Response({
            "seasonal_pattern": seasonal_pattern,
            "year_over_year": yoy_data,
            "peak_months": [m["month"] for m in seasonal_pattern if m["is_peak"]],
            "low_months": [m["month"] for m in seasonal_pattern if m["is_low"]],
        })