"""
AI & Intelligence Services for Fleet Management.

Features:
1. AI Route Cost & Freight Rate Estimator
2. Fuel Theft & Mileage Anomaly Detection
3. Natural Language Operations Copilot
"""

from __future__ import annotations

import json
import logging
import os
import statistics
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone as dt_timezone
from decimal import Decimal
from typing import Any
from collections import defaultdict

from django.conf import settings
from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    FleetVehicle, FleetDriver, FleetTrip, FleetTripStop, TransportOrder,
    FleetCustomer, LorryReceipt, TripExpenseLine,
    DriverSafetyEvent, DriverScoreCard,
)

logger = logging.getLogger("fleet.ai")


# =============================================================================
# Configuration
# =============================================================================

@dataclass
class AIConfig:
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    use_local_llm: bool = False
    local_llm_url: str = "http://localhost:11434"

    @classmethod
    def from_env(cls) -> "AIConfig":
        return cls(
            openai_api_key=os.environ.get("OPENAI_API_KEY", "").strip(),
            openai_model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            gemini_api_key=os.environ.get("GEMINI_API_KEY", "").strip(),
            gemini_model=os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            use_local_llm=os.environ.get("AI_USE_LOCAL_LLM", "false").lower() == "true",
            local_llm_url=os.environ.get("AI_LOCAL_LLM_URL", "http://localhost:11434").rstrip("/"),
        )


# =============================================================================
# LLM Client
# =============================================================================

class LLMClient:
    """Unified LLM client supporting OpenAI, Gemini, and local LLMs."""

    def __init__(self, config: AIConfig):
        self._cfg = config

    def complete(self, prompt: str, system_prompt: str = "", max_tokens: int = 2000, temperature: float = 0.1) -> str:
        """Generate completion from LLM."""
        if self._cfg.use_local_llm:
            return self._local_complete(prompt, system_prompt, max_tokens, temperature)
        elif self._cfg.openai_api_key:
            return self._openai_complete(prompt, system_prompt, max_tokens, temperature)
        elif self._cfg.gemini_api_key:
            return self._gemini_complete(prompt, system_prompt, max_tokens, temperature)
        else:
            raise ValueError("No LLM provider configured")

    def _openai_complete(self, prompt: str, system_prompt: str, max_tokens: int, temperature: float) -> str:
        payload = {
            "model": self._cfg.openai_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=data,
            headers={
                "Authorization": f"Bearer {self._cfg.openai_api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                return result["choices"][0]["message"]["content"]
        except Exception as exc:
            logger.error("OpenAI completion failed: %s", exc)
            raise

    def _gemini_complete(self, prompt: str, system_prompt: str, max_tokens: int, temperature: float) -> str:
        payload = {
            "contents": [
                {"role": "user", "parts": [{"text": f"{system_prompt}\n\n{prompt}"}]}
            ],
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "temperature": temperature,
            },
        }
        data = json.dumps(payload).encode("utf-8")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self._cfg.gemini_model}:generateContent?key={self._cfg.gemini_api_key}"
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                return result["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as exc:
            logger.error("Gemini completion failed: %s", exc)
            raise

    def _local_complete(self, prompt: str, system_prompt: str, max_tokens: int, temperature: float) -> str:
        """Call local LLM (Ollama, etc.)."""
        payload = {
            "model": "llama3",  # Default
            "prompt": f"{system_prompt}\n\n{prompt}",
            "stream": False,
            "options": {
                "num_predict": max_tokens,
                "temperature": temperature,
            },
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self._cfg.local_llm_url}/api/generate",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                return result.get("response", "")
        except Exception as exc:
            logger.error("Local LLM completion failed: %s", exc)
            raise


# =============================================================================
# 1. AI Route Cost & Freight Rate Estimator
# =============================================================================

@dataclass
class RouteCostEstimate:
    """Estimated route cost breakdown."""
    origin: str
    destination: str
    distance_km: float
    estimated_time_hours: float

    # Cost breakdown
    fuel_cost: Decimal
    toll_cost: Decimal
    driver_cost: Decimal
    maintenance_cost: Decimal
    overhead_cost: Decimal
    total_cost: Decimal

    # Per unit
    cost_per_km: Decimal
    cost_per_tonne_km: Decimal | None
    suggested_rate_per_km: Decimal
    suggested_rate_per_tonne: Decimal | None

    # Confidence
    confidence_score: float
    assumptions: list[str]
    breakdown: dict[str, Decimal]


class RouteCostEstimator:
    """AI-powered route cost and freight rate estimator."""

    def __init__(self, tenant, config: AIConfig = None):
        self.tenant = tenant
        self.config = config or AIConfig.from_env()
        self.llm = LLMClient(self.config)

    def estimate(self, order: TransportOrder, vehicle: FleetVehicle = None) -> RouteCostEstimate:
        """Estimate cost for a transport order."""
        # Get historical data for similar routes
        historical_data = self._get_historical_data(order.origin, order.destination, vehicle)

        # Calculate base costs
        distance = self._estimate_distance(order)
        time_hours = self._estimate_time(distance, vehicle)

        # Fuel cost
        fuel_cost = self._estimate_fuel_cost(distance, vehicle)

        # Toll cost
        toll_cost = self._estimate_toll_cost(order.origin, order.destination)

        # Driver cost
        driver_cost = self._estimate_driver_cost(time_hours)

        # Maintenance cost
        maintenance_cost = self._estimate_maintenance_cost(distance, vehicle)

        # Overhead
        overhead_cost = self._estimate_overhead(total_direct_cost=fuel_cost+toll_cost+driver_cost+maintenance_cost)

        total_cost = fuel_cost + toll_cost + driver_cost + maintenance_cost + overhead_cost
        cost_per_km = (total_cost / Decimal(str(max(distance, 1)))).quantize(Decimal("0.01"))

        # Suggested rate with margin
        margin = Decimal("0.25")  # 25% margin
        suggested_rate = (cost_per_km * (Decimal("1") + margin)).quantize(Decimal("0.01"))

        # Per tonne if weight known
        cost_per_tonne_km = None
        suggested_rate_per_tonne = None
        if order.load_quantity and order.load_quantity > 0:
            cost_per_tonne_km = (cost_per_km / order.load_quantity).quantize(Decimal("0.01"))
            suggested_rate_per_tonne = (suggested_rate / order.load_quantity).quantize(Decimal("0.01"))

        # Confidence based on historical data availability
        confidence = min(len(historical_data) / 10, 1.0) * 0.7 + 0.3

        assumptions = [
            f"Distance: {distance:.0f} km (estimated)",
            f"Fuel efficiency: {vehicle.expected_km_per_litre if vehicle else '4.0'} km/l",
            f"Fuel price: ₹{self._get_current_fuel_price():.2f}/litre",
            f"Driver rate: ₹{self._get_driver_rate_per_hour():.0f}/hour",
            f"Maintenance: ₹{Decimal('2.50')}/km",
            f"Overhead: 15% of direct costs",
            f"Margin: 25%",
        ]

        breakdown = {
            "fuel": fuel_cost,
            "toll": toll_cost,
            "driver": driver_cost,
            "maintenance": maintenance_cost,
            "overhead": overhead_cost,
            "total": total_cost,
        }

        return RouteCostEstimate(
            origin=order.origin,
            destination=order.destination,
            distance_km=distance,
            estimated_time_hours=time_hours,
            fuel_cost=fuel_cost,
            toll_cost=toll_cost,
            driver_cost=driver_cost,
            maintenance_cost=maintenance_cost,
            overhead_cost=overhead_cost,
            total_cost=total_cost,
            cost_per_km=cost_per_km,
            cost_per_tonne_km=cost_per_tonne_km,
            suggested_rate_per_km=suggested_rate,
            suggested_rate_per_tonne=suggested_rate_per_tonne,
            confidence_score=confidence,
            assumptions=assumptions,
            breakdown=breakdown,
        )

    def _get_historical_data(self, origin: str, destination: str, vehicle: FleetVehicle = None) -> list:
        """Get historical trip data for similar routes."""
        trips = FleetTrip.objects.filter(
            tenant=self.tenant,
            origin__icontains=origin,
            destination__icontains=destination,
            status="COMPLETED",
        ).select_related("vehicle", "order")

        if vehicle:
            trips = trips.filter(vehicle_type=vehicle.vehicle_type)

        return list(trips[:50])

    def _estimate_distance(self, order: TransportOrder) -> float:
        """Estimate distance between origin and destination."""
        # In production, use Google Maps or OSRM
        # For now, use coordinates if available
        if order.origin_latitude and order.origin_longitude and order.destination_latitude and order.destination_longitude:
            return self._haversine_distance(
                float(order.origin_latitude), float(order.origin_longitude),
                float(order.destination_latitude), float(order.destination_longitude)
            )

        # Fallback: rough estimate based on known routes
        known_routes = {
            ("Mumbai", "Delhi"): 1400,
            ("Mumbai", "Bangalore"): 980,
            ("Delhi", "Bangalore"): 2100,
            ("Chennai", "Bangalore"): 350,
            ("Kolkata", "Mumbai"): 1950,
            ("Hyderabad", "Chennai"): 620,
        }

        for (o, d), dist in known_routes.items():
            if o.lower() in order.origin.lower() and d.lower() in order.destination.lower():
                return float(dist)

        # Default: assume 500 km
        return 500.0

    def _haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        from math import radians, sin, cos, sqrt, atan2
        R = 6371.0
        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * atan2(sqrt(a), sqrt(1-a))
        return R * c

    def _estimate_time(self, distance_km: float, vehicle: FleetVehicle = None) -> float:
        """Estimate travel time in hours."""
        avg_speed = 50.0  # km/h average
        if vehicle and vehicle.expected_km_per_litre:
            # Adjust based on vehicle type
            pass
        driving_time = distance_km / avg_speed
        # Add breaks, loading/unloading
        return driving_time * 1.2 + 2  # 2 hours for loading/unloading

    def _estimate_fuel_cost(self, distance_km: float, vehicle: FleetVehicle = None) -> Decimal:
        efficiency = Decimal(str(vehicle.expected_km_per_litre if vehicle and vehicle.expected_km_per_litre else 4.0))
        fuel_price = Decimal(str(self._get_current_fuel_price()))
        litres_needed = Decimal(str(distance_km)) / efficiency
        return (litres_needed * fuel_price).quantize(Decimal("0.01"))

    def _get_current_fuel_price(self) -> float:
        """Get current diesel price. In production, integrate with fuel price API."""
        return 92.50  # ₹/litre

    def _estimate_toll_cost(self, origin: str, destination: str) -> Decimal:
        """Estimate toll costs for route."""
        # In production, use toll API
        distance = self._estimate_distance_rough(origin, destination)
        # Rough estimate: ₹1.5-2.5 per km on highways
        toll_per_km = Decimal("2.00")
        return (Decimal(str(distance)) * toll_per_km).quantize(Decimal("0.01"))

    def _estimate_distance_rough(self, origin: str, destination: str) -> float:
        return self._estimate_distance(TransportOrder(origin=origin, destination=destination))

    def _estimate_driver_cost(self, hours: float) -> Decimal:
        rate_per_hour = Decimal(str(self._get_driver_rate_per_hour()))
        return (Decimal(str(hours)) * rate_per_hour).quantize(Decimal("0.01"))

    def _get_driver_rate_per_hour(self) -> float:
        return 150.0  # ₹/hour

    def _estimate_maintenance_cost(self, distance_km: float, vehicle: FleetVehicle = None) -> Decimal:
        maintenance_per_km = Decimal("2.50")  # ₹/km
        return (Decimal(str(distance_km)) * maintenance_per_km).quantize(Decimal("0.01"))

    def _estimate_overhead(self, total_direct_cost: Decimal) -> Decimal:
        overhead_pct = Decimal("0.15")  # 15%
        return (total_direct_cost * overhead_pct).quantize(Decimal("0.01"))

    def compare_quotes(self, order: TransportOrder, external_quotes: list[dict]) -> dict:
        """Compare external quotes with AI estimate."""
        estimate = self.estimate(order)

        comparisons = []
        for quote in external_quotes:
            quoted_rate = Decimal(str(quote.get("rate_per_km", 0)))
            difference = quote["rate_per_km"] - float(estimate.suggested_rate_per_km)
            pct_diff = (Decimal(str(difference)) / estimate.suggested_rate_per_km * Decimal("100")).quantize(Decimal("0.1"))

            comparisons.append({
                "provider": quote.get("provider", "Unknown"),
                "quoted_rate": float(quoted_rate),
                "ai_rate": float(estimate.suggested_rate_per_km),
                "difference_pct": float(pct_diff),
                "recommendation": "ACCEPT" if quoted_rate <= estimate.suggested_rate_per_km * Decimal("1.05") else "NEGOTIATE",
            })

        return {
            "ai_estimate": {
                "suggested_rate_per_km": float(estimate.suggested_rate_per_km),
                "total_cost": float(estimate.total_cost),
                "confidence": estimate.confidence_score,
            },
            "comparisons": comparisons,
            "recommendation": "Use AI estimate as baseline for negotiations",
        }


# =============================================================================
# 2. Fuel Theft & Mileage Anomaly Detection
# =============================================================================

@dataclass
class FuelAnomaly:
    """Detected fuel anomaly."""
    vehicle_id: str
    vehicle_reg: str
    anomaly_type: str  # THEFT, MILEAGE_MISMATCH, RATE_ANOMALY, ODOMETER_TAMPERING
    severity: str  # LOW, MEDIUM, HIGH, CRITICAL
    description: str
    evidence: dict
    detected_at: datetime
    confidence: float
    estimated_loss: Decimal | None


class FuelTheftDetector:
    """AI-powered fuel theft and mileage anomaly detection."""

    def __init__(self, tenant, config: AIConfig = None):
        self.tenant = tenant
        self.config = config or AIConfig.from_env()
        self.llm = LLMClient(self.config)

    def analyze_vehicle(self, vehicle: FleetVehicle, days: int = 30) -> list[FuelAnomaly]:
        """Analyze a vehicle for fuel anomalies over a period."""
        anomalies = []
        end_date = timezone.now()
        start_date = end_date - timedelta(days=days)

        # Get fuel transactions
        fuel_expenses = TripExpenseLine.objects.filter(
            tenant=self.tenant,
            trip__vehicle=vehicle,
            category=TripExpenseLine.Category.FUEL,
            incurred_at__gte=start_date.date(),
            incurred_at__lte=end_date.date(),
        ).select_related("trip").order_by("incurred_at")

        if not fuel_expenses.exists():
            return anomalies

        # Get GPS distance for same period
        trips = FleetTrip.objects.filter(
            tenant=self.tenant,
            vehicle=vehicle,
            starts_at__gte=timezone.now() - timedelta(days=days),
            status="COMPLETED",
        ).order_by("starts_at")

        # 1. Check mileage consistency
        mileage_anomalies = self._check_mileage_consistency(vehicle, fuel_expenses, trips)
        anomalies.extend(mileage_anomalies)

        # 2. Check fuel rate anomalies
        rate_anomalies = self._check_fuel_rate_anomalies(fuel_expenses)
        anomalies.extend(rate_anomalies)

        # 3. Check odometer tampering
        odometer_anomalies = self._check_odometer_tampering(vehicle, fuel_expenses, trips)
        anomalies.extend(odometer_anomalies)

        # 4. Check for fuel theft patterns (sudden drops)
        theft_anomalies = self._check_fuel_theft_patterns(vehicle, fuel_expenses, trips)
        anomalies.extend(theft_anomalies)

        return anomalies

    def _check_mileage_consistency(self, vehicle: FleetVehicle, fuel_expenses, trips) -> list:
        """Check if fuel consumption matches expected mileage."""
        anomalies = []

        # Calculate actual km per litre from GPS
        gps_km = sum(t.distance_km for t in trips if t.distance_km)
        total_litres = sum(e.quantity_litres for e in fuel_expenses if e.quantity_litres)

        if gps_km > 0 and total_litres > 0:
            actual_kmpl = gps_km / total_litres
            expected_kmpl = float(vehicle.expected_km_per_litre) if vehicle.expected_km_per_litre else 4.0

            variance_pct = abs(actual_kmpl - expected_kmpl) / expected_kmpl * 100

            if variance_pct > 25:  # More than 25% variance
                anomalies.append(FuelAnomaly(
                    vehicle_id=str(vehicle.id),
                    vehicle_reg=vehicle.registration_number,
                    anomaly_type="MILEAGE_MISMATCH",
                    severity="HIGH" if variance_pct > 50 else "MEDIUM",
                    description=f"Actual mileage {actual_kmpl:.1f} km/l vs expected {expected_kmpl:.1f} km/l ({variance_pct:.1f}% variance)",
                    evidence={
                        "actual_kmpl": round(actual_kmpl, 2),
                        "expected_kmpl": expected_kmpl,
                        "variance_pct": round(variance_pct, 1),
                        "gps_km": gps_km,
                        "total_litres": float(total_litres),
                    },
                    detected_at=timezone.now(),
                    confidence=min(variance_pct / 100, 1.0),
                    estimated_loss=None,
                ))

        return anomalies

    def _check_fuel_rate_anomalies(self, fuel_expenses) -> list:
        """Check for unusual fuel rates."""
        anomalies = []
        market_rate = Decimal("92.50")  # Would come from API

        for expense in fuel_expenses:
            if expense.rate_per_litre and expense.rate_per_litre > 0:
                variance = (expense.rate_per_litre - market_rate) / market_rate * 100
                if abs(variance) > 20:  # 20% variance
                    anomalies.append(FuelAnomaly(
                        vehicle_id="",  # Would be filled from trip
                        vehicle_reg="",
                        anomaly_type="RATE_ANOMALY",
                        severity="MEDIUM" if abs(variance) < 50 else "HIGH",
                        description=f"Fuel rate ₹{expense.rate_per_litre:.2f}/l vs market ₹{market_rate:.2f}/l ({variance:.1f}% variance)",
                        evidence={
                            "charged_rate": float(expense.rate_per_litre),
                            "market_rate": float(market_rate),
                            "variance_pct": float(variance),
                            "station": expense.payee,
                            "date": str(expense.incurred_at),
                        },
                        detected_at=timezone.now(),
                        confidence=min(abs(variance) / 100, 1.0),
                        estimated_loss=None,
                    ))

        return anomalies

    def _check_odometer_tampering(self, vehicle: FleetVehicle, fuel_expenses, trips) -> list:
        """Check for odometer tampering (rollbacks or jumps)."""
        anomalies = []

        # Get odometer readings from fuel expenses
        readings = []
        for expense in fuel_expenses:
            if expense.odometer_km:
                readings.append({
                    "date": expense.incurred_at,
                    "odometer": expense.odometer_km,
                    "trip": expense.trip,
                })

        # Also check trip end odometers
        for trip in trips:
            if trip.end_odometer:
                readings.append({
                    "date": trip.ends_at.date() if trip.ends_at else trip.starts_at.date(),
                    "odometer": trip.end_odometer,
                    "trip": trip,
                })

        readings.sort(key=lambda x: x["date"])

        for i in range(1, len(readings)):
            prev = readings[i-1]
            curr = readings[i]
            diff = curr["odometer"] - prev["odometer"]
            days_diff = (curr["date"] - prev["date"]).days

            if diff < 0:
                # Odometer rollback
                anomalies.append(FuelAnomaly(
                    vehicle_id=str(vehicle.id),
                    vehicle_reg=vehicle.registration_number,
                    anomaly_type="ODOMETER_TAMPERING",
                    severity="CRITICAL",
                    description=f"Odometer rollback detected: {prev['odometer']} → {curr['odometer']} ({-diff} km rollback)",
                    evidence={
                        "previous_odometer": float(prev["odometer"]),
                        "current_odometer": float(curr["odometer"]),
                        "rollback_km": float(-diff),
                        "previous_date": str(prev["date"]),
                        "current_date": str(curr["date"]),
                    },
                    detected_at=timezone.now(),
                    confidence=0.95,
                    estimated_loss=None,
                ))
            elif diff > 5000 and days_diff < 7:
                # Unrealistic jump (>5000 km in a week)
                anomalies.append(FuelAnomaly(
                    vehicle_id=str(vehicle.id),
                    vehicle_reg=vehicle.registration_number,
                    anomaly_type="ODOMETER_TAMPERING",
                    severity="HIGH",
                    description=f"Odometer jump: {prev['odometer']} → {curr['odometer']} (+{diff} km in {days_diff} days)",
                    evidence={
                        "previous_odometer": float(prev["odometer"]),
                        "current_odometer": float(curr["odometer"]),
                        "jump_km": float(diff),
                        "days_diff": days_diff,
                    },
                    detected_at=timezone.now(),
                    confidence=0.8,
                    estimated_loss=None,
                ))

        return anomalies

    def _check_fuel_theft_patterns(self, vehicle: FleetVehicle, fuel_expenses, trips) -> list:
        """Detect fuel theft patterns (sudden consumption spikes)."""
        anomalies = []

        # Group by week
        weekly_data = defaultdict(lambda: {"litres": Decimal("0"), "km": 0, "cost": Decimal("0")})

        for expense in fuel_expenses:
            week_start = expense.incurred_at - timedelta(days=expense.incurred_at.weekday())
            weekly_data[week_start]["litres"] += expense.quantity_litres or Decimal("0")
            weekly_data[week_start]["cost"] += expense.amount or Decimal("0")

        for trip in FleetTrip.objects.filter(
            tenant=self.tenant,
            vehicle=vehicle,
            starts_at__gte=timezone.now() - timedelta(days=30),
            status="COMPLETED",
        ):
            week_start = trip.starts_at.date() - timedelta(days=trip.starts_at.weekday())
            weekly_data[week_start]["km"] += trip.distance_km or 0

        # Check for weeks with high fuel but low km
        for week_start, data in weekly_data.items():
            if data["litres"] > 0 and data["km"] > 0:
                kmpl = data["km"] / data["litres"]
                if kmpl < 2.0:  # Very low mileage
                    anomalies.append(FuelAnomaly(
                        vehicle_id=str(vehicle.id),
                        vehicle_reg=vehicle.registration_number,
                        anomaly_type="THEFT",
                        severity="HIGH",
                        description=f"Week {week_start}: Very low mileage {kmpl:.1f} km/l (possible fuel theft/siphoning)",
                        evidence={
                            "week": str(week_start),
                            "kmpl": round(kmpl, 1),
                            "litres": float(data["litres"]),
                            "km": data["km"],
                            "cost": float(data["cost"]),
                        },
                        detected_at=timezone.now(),
                        confidence=0.7,
                        estimated_loss=(data["litres"] * Decimal("92.50")) * Decimal("0.3"),  # Estimate 30% loss
                    ))

        return anomalies

    def analyze_all_vehicles(self, days: int = 30) -> dict:
        """Analyze all active vehicles."""
        vehicles = FleetVehicle.objects.filter(tenant=self.tenant, is_active=True)
        all_anomalies = []
        vehicle_summaries = []

        for vehicle in vehicles:
            anomalies = self.analyze_vehicle(vehicle, days)
            all_anomalies.extend(anomalies)

            vehicle_summaries.append({
                "vehicle_id": str(vehicle.id),
                "registration": vehicle.registration_number,
                "anomaly_count": len(anomalies),
                "critical_count": len([a for a in anomalies if a.severity == "CRITICAL"]),
                "high_count": len([a for a in anomalies if a.severity == "HIGH"]),
            })

        # Sort by total anomalies
        vehicle_summaries.sort(key=lambda x: x["anomaly_count"], reverse=True)

        return {
            "total_anomalies": len(all_anomalies),
            "critical_count": len([a for a in all_anomalies if a.severity == "CRITICAL"]),
            "high_count": len([a for a in all_anomalies if a.severity == "HIGH"]),
            "medium_count": len([a for a in all_anomalies if a.severity == "MEDIUM"]),
            "vehicles_analyzed": len(vehicle_summaries),
            "top_anomalous_vehicles": vehicle_summaries[:10],
            "all_anomalies": [
                {
                    "vehicle": a.vehicle_reg,
                    "type": a.anomaly_type,
                    "severity": a.severity,
                    "description": a.description,
                    "confidence": a.confidence,
                    "detected_at": a.detected_at.isoformat(),
                } for a in all_anomalies
            ],
        }


# =============================================================================
# 3. Natural Language Operations Copilot
# =============================================================================

@dataclass
class CopilotResponse:
    """Response from the operations copilot."""
    answer: str
    data: dict | list | None
    query_type: str
    confidence: float
    suggested_actions: list[str]
    sql_query: str | None = None


class OperationsCopilot:
    """Natural language copilot for fleet operations."""

    def __init__(self, tenant, config: AIConfig = None):
        self.tenant = tenant
        self.config = config or AIConfig.from_env()
        self.llm = LLMClient(self.config)

        # Define available tools/functions
        self.tools = {
            "get_vehicle_status": {
                "description": "Get status of vehicles (active, maintenance, location)",
                "parameters": {"filters": "object"},
            },
            "get_driver_performance": {
                "description": "Get driver scorecards and safety metrics",
                "parameters": {"period": "string", "driver_id": "string"},
            },
            "get_trip_status": {
                "description": "Get active/completed trip status",
                "parameters": {"trip_id": "string", "status": "string"},
            },
            "get_fuel_efficiency": {
                "description": "Get fuel efficiency by vehicle/driver",
                "parameters": {"vehicle_id": "string", "period_days": "integer"},
            },
            "get_pending_approvals": {
                "description": "Get pending approvals (invoices, expenses, maintenance)",
                "parameters": {},
            },
            "get_financial_summary": {
                "description": "Get financial summary (receivables, payables, revenue)",
                "parameters": {"period": "string"},
            },
            "get_incidents": {
                "description": "Get recent incidents and breakdowns",
                "parameters": {"days": "integer", "status": "string"},
            },
            "get_inventory_alerts": {
                "description": "Get low stock and critical part alerts",
                "parameters": {},
            },
        }

    def ask(self, question: str) -> CopilotResponse:
        """Process natural language question and return answer."""
        # Determine query type and extract parameters
        query_info = self._classify_query(question)

        # Execute appropriate tool
        data = self._execute_tool(query_info)

        # Generate natural language response
        answer = self._generate_answer(question, query_info, data)

        return CopilotResponse(
            answer=answer,
            data=data,
            query_type=query_info.get("type", "general"),
            confidence=0.85,
            suggested_actions=self._suggest_actions(query_info, data),
            sql_query=query_info.get("sql"),
        )

    def _classify_query(self, question: str) -> dict:
        """Classify the query and extract parameters using LLM."""
        system_prompt = """You are a query classifier for a fleet management system.
Classify the user's question into one of these types:
1. vehicle_status - Vehicle location, status, maintenance
2. driver_performance - Driver scorecards, safety, efficiency
3. trip_status - Trip tracking, active/completed trips
4. fuel_efficiency - Fuel consumption, mileage, costs
4. pending_approvals - Invoices, expenses, maintenance approvals
5. financial_summary - Revenue, receivables, payables, costs
6. incidents - Breakdowns, accidents, SOS
7. inventory_alerts - Low stock, critical parts
8. general - General questions

Extract relevant parameters (IDs, dates, filters).
Return JSON with: type, parameters, confidence, sql (if applicable)."""

        prompt = f"Question: {question}"

        try:
            result = self.llm.complete(prompt, system_prompt, max_tokens=500, temperature=0.1)
            # Try to parse JSON from response
            import re
            json_match = re.search(r'\{.*\}', result, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except Exception:
            pass

        # Fallback: simple keyword matching
        return self._fallback_classify(question)

    def _fallback_classify(self, question: str) -> dict:
        """Fallback classification using keywords."""
        q = question.lower()

        if any(kw in q for kw in ["vehicle", "truck", "location", "where is", "status"]):
            return {"type": "vehicle_status", "parameters": {}, "confidence": 0.7}
        elif any(kw in q for kw in ["driver", "scorecard", "safety", "bonus", "performance"]):
            return {"type": "driver_performance", "parameters": {}, "confidence": 0.7}
        elif any(kw in q for kw in ["trip", "shipment", "delivery", "lr", "lorry receipt"]):
            return {"type": "trip_status", "parameters": {}, "confidence": 0.7}
        elif any(kw in q for kw in ["fuel", "mileage", "efficiency", "kmpl", "consumption"]):
            return {"type": "fuel_efficiency", "parameters": {}, "confidence": 0.7}
        elif any(kw in q for kw in ["approval", "approve", "pending", "invoice", "expense"]):
            return {"type": "pending_approvals", "parameters": {}, "confidence": 0.7}
        elif any(kw in q for kw in ["revenue", "receivable", "payable", "financial", "cost", "profit"]):
            return {"type": "financial_summary", "parameters": {}, "confidence": 0.7}
        elif any(kw in q for kw in ["breakdown", "accident", "incident", "sos", "emergency"]):
            return {"type": "incidents", "parameters": {}, "confidence": 0.7}
        elif any(kw in q for kw in ["stock", "inventory", "part", "low stock", "alert"]):
            return {"type": "inventory_alerts", "parameters": {}, "confidence": 0.7}
        else:
            return {"type": "general", "parameters": {}, "confidence": 0.5}

    def _execute_tool(self, query_info: dict) -> Any:
        """Execute the appropriate tool based on query type."""
        qtype = query_info.get("type", "general")
        params = query_info.get("parameters", {})

        if qtype == "vehicle_status":
            return self._get_vehicle_status(params)
        elif qtype == "driver_performance":
            return self._get_driver_performance(params)
        elif qtype == "trip_status":
            return self._get_trip_status(params)
        elif qtype == "fuel_efficiency":
            return self._get_fuel_efficiency(params)
        elif qtype == "pending_approvals":
            return self._get_pending_approvals(params)
        elif qtype == "financial_summary":
            return self._get_financial_summary(params)
        elif qtype == "incidents":
            return self._get_incidents(params)
        elif qtype == "inventory_alerts":
            return self._get_inventory_alerts(params)
        else:
            return {"message": "I can help with vehicle status, driver performance, trips, fuel, approvals, financials, incidents, and inventory."}

    def _get_vehicle_status(self, params: dict) -> dict:
        vehicles = FleetVehicle.objects.filter(tenant=self.tenant).select_related("vehicle_type")
        if params.get("status"):
            vehicles = vehicles.filter(status=params["status"])

        data = []
        for v in vehicles[:50]:
            data.append({
                "id": str(v.id),
                "registration": v.registration_number,
                "type": v.vehicle_type,
                "status": v.status,
                "capacity": str(v.capacity) if v.capacity else None,
            })

        return {
            "total": vehicles.count(),
            "vehicles": data,
            "summary": {
                "active": vehicles.filter(status="ACTIVE").count(),
                "maintenance": vehicles.filter(status="MAINTENANCE").count(),
                "inactive": vehicles.filter(status="INACTIVE").count(),
            }
        }

    def _get_driver_performance(self, params: dict) -> dict:
        period = params.get("period", "MONTHLY")
        driver_id = params.get("driver_id")

        scorecards = DriverScoreCard.objects.filter(
            tenant=self.tenant, period=period
        ).select_related("driver")

        if driver_id:
            scorecards = scorecards.filter(driver_id=driver_id)

        data = []
        for sc in scorecards.order_by("-overall_score")[:20]:
            data.append({
                "driver_id": str(sc.driver_id),
                "driver_name": sc.driver.name,
                "overall_score": float(sc.overall_score),
                "safety_score": float(sc.safety_score),
                "fuel_kmpl": float(sc.fuel_efficiency_kmpl),
                "on_time_rate": float(sc.on_time_delivery_rate),
                "rating": sc.rating,
                "bonus_eligible": sc.bonus_eligible,
                "bonus_amount": float(sc.bonus_amount),
            })

        return {"period": period, "drivers": data}

    def _get_trip_status(self, params: dict) -> dict:
        trip_id = params.get("trip_id")
        status = params.get("status")

        trips = FleetTrip.objects.filter(tenant=self.tenant).select_related("vehicle", "driver", "order")

        if trip_id:
            trips = trips.filter(id=trip_id)
        if status:
            trips = trips.filter(status=status)

        data = []
        for t in trips[:20]:
            data.append({
                "id": str(t.id),
                "trip_number": t.trip_number,
                "vehicle": t.vehicle.registration_number if t.vehicle else None,
                "driver": t.driver.name if t.driver else None,
                "origin": t.origin,
                "destination": t.destination,
                "status": t.status,
                "starts_at": t.starts_at.isoformat() if t.starts_at else None,
                "ends_at": t.ends_at.isoformat() if t.ends_at else None,
            })

        return {"trips": data, "total": trips.count()}

    def _get_fuel_efficiency(self, params: dict) -> dict:
        vehicle_id = params.get("vehicle_id")
        days = params.get("period_days", 30)

        start_date = timezone.now() - timedelta(days=days)

        trips = FleetTrip.objects.filter(
            tenant=self.tenant,
            starts_at__gte=timezone.now() - timedelta(days=days),
            status="COMPLETED",
        ).select_related("vehicle")

        if vehicle_id:
            trips = trips.filter(vehicle_id=vehicle_id)

        fuel_expenses = TripExpenseLine.objects.filter(
            tenant=self.tenant,
            trip__in=trips,
            category="FUEL",
        ).select_related("trip", "trip__vehicle")

        # Aggregate by vehicle
        vehicle_stats = defaultdict(lambda: {"km": 0, "litres": Decimal("0"), "cost": Decimal("0"), "trips": 0})

        for trip in trips:
            if trip.distance_km:
                vehicle_stats[trip.vehicle_id]["km"] += trip.distance_km
                vehicle_stats[trip.vehicle_id]["trips"] += 1

        for exp in fuel_expenses:
            v_id = exp.trip.vehicle_id
            if exp.quantity_litres:
                vehicle_stats[v_id]["litres"] += exp.quantity_litres
            vehicle_stats[v_id]["cost"] += exp.amount or Decimal("0")

        results = []
        for v_id, stats in vehicle_stats.items():
            if stats["litres"] > 0:
                kmpl = stats["km"] / stats["litres"]
                results.append({
                    "vehicle_id": str(v_id),
                    "km": stats["km"],
                    "litres": float(stats["litres"]),
                    "kmpl": round(stats["km"] / stats["litres"], 2),
                    "cost": float(stats["cost"]),
                    "trips": stats["trips"],
                })

        results.sort(key=lambda x: x["kmpl"])
        return {"period_days": days, "vehicles": results}

    def _get_pending_approvals(self, params: dict) -> dict:
        from invoices.models import Invoice
        from approvals.models import ApprovalRequest
        from exceptions_app.models import InvoiceException

        pending_invoices = Invoice.objects.filter(
            tenant=self.tenant, status__in=["DRAFT", "PENDING_APPROVAL"]
        ).count()

        pending_approvals = ApprovalRequest.objects.filter(
            tenant=self.tenant, status="PENDING"
        ).count()

        pending_exceptions = InvoiceException.objects.filter(
            tenant=self.tenant, status__in=["OPEN", "UNDER_REVIEW"]
        ).count()

        return {
            "pending_invoices": pending_invoices,
            "pending_approvals": pending_approvals,
            "pending_exceptions": pending_exceptions,
            "total_pending": pending_invoices + pending_approvals + pending_exceptions,
        }

    def _get_financial_summary(self, params: dict) -> dict:
        from invoices.models import Invoice
        from payments.models import Payment
        period_days = int(params.get("period", "30"))
        start_date = timezone.now() - timedelta(days=period_days)

        # Receivables
        receivables = Invoice.objects.filter(
            tenant=self.tenant,
            invoice_date__gte=start_date.date(),
            status__in=["ISSUED", "PARTIALLY_PAID"],
        ).aggregate(
            total=Sum("invoice_total"),
            paid=Sum("paid_amount"),
        )

        # Collections
        collections = Payment.objects.filter(
            tenant=self.tenant,
            paid_at__gte=start_date.date(),
        ).aggregate(total=Sum("amount"))

        return {
            "period_days": period_days,
            "receivables": {
                "total": float(receivables["total"] or 0),
                "paid": float(receivables["paid"] or 0),
                "outstanding": float((receivables["total"] or 0) - (receivables["paid"] or 0)),
            },
            "collections": float(collections["total"] or 0),
        }

    def _get_incidents(self, params: dict) -> dict:
        days = params.get("days", 30)
        status = params.get("status")

        start_date = timezone.now() - timedelta(days=days)
        incidents = Incident.objects.filter(
            tenant=self.tenant, occurred_at__gte=start_date
        ).select_related("vehicle", "driver")

        if status:
            incidents = incidents.filter(status=status)

        data = []
        for inc in incidents[:30]:
            data.append({
                "id": str(inc.id),
                "type": inc.incident_type,
                "severity": inc.severity,
                "status": inc.status,
                "vehicle": inc.vehicle.registration_number if inc.vehicle else None,
                "driver": inc.driver.name if inc.driver else None,
                "occurred_at": inc.occurred_at.isoformat(),
                "description": inc.description[:100],
            })

        return {
            "total": incidents.count(),
            "by_type": {
                "ACCIDENT": incidents.filter(incident_type="ACCIDENT").count(),
                "BREAKDOWN": incidents.filter(incident_type="BREAKDOWN").count(),
                "FLAT_TYRE": incidents.filter(incident_type="FLAT_TYRE").count(),
            },
            "by_severity": {
                "CRITICAL": incidents.filter(severity="CRITICAL").count(),
                "HIGH": incidents.filter(severity="HIGH").count(),
                "MEDIUM": incidents.filter(severity="MEDIUM").count(),
            },
            "incidents": data,
        }

    def _get_inventory_alerts(self, params: dict) -> dict:
        from fleet.models import StockAlert
        alerts = StockAlert.objects.filter(
            tenant=self.tenant, status="OPEN"
        ).select_related("workshop", "part")

        data = []
        for alert in alerts[:30]:
            data.append({
                "id": str(alert.id),
                "workshop": alert.workshop.name,
                "part": alert.part.name,
                "part_number": alert.part.part_number,
                "type": alert.alert_type,
                "current_qty": float(alert.current_quantity),
                "threshold": float(alert.threshold_quantity),
            })

        return {
            "total_open": alerts.count(),
            "critical": alerts.filter(alert_type="CRITICAL_PART").count(),
            "out_of_stock": alerts.filter(alert_type="OUT_OF_STOCK").count(),
            "alerts": data,
        }

    def _generate_answer(self, question: str, query_info: dict, data: Any) -> str:
        """Generate natural language answer from data."""
        system_prompt = """You are a helpful fleet operations assistant. 
Generate a concise, actionable answer based on the data provided.
Be specific with numbers and highlight key insights.
Keep it professional and easy to read."""

        prompt = f"Question: {question}\n\nData: {json.dumps(data, default=str)}\n\nProvide a clear answer:"

        try:
            return self.llm.complete(prompt, system_prompt, max_tokens=500, temperature=0.2)
        except Exception:
            # Fallback to template-based response
            return self._template_answer(query_info.get("type", "general"), data)

    def _template_answer(self, qtype: str, data: Any) -> str:
        """Template-based answer generation."""
        if qtype == "vehicle_status":
            summary = data.get("summary", {})
            return (f"📊 **Vehicle Status Summary**\n"
                    f"• Active: {summary.get('active', 0)}\n"
                    f"• In Maintenance: {summary.get('maintenance', 0)}\n"
                    f"• Inactive: {summary.get('inactive', 0)}\n"
                    f"• Total: {data.get('total', 0)}")

        elif qtype == "driver_performance":
            drivers = data.get("drivers", [])
            if not drivers:
                return "No driver scorecards found for this period."
            top = drivers[0] if drivers else None
            return (f"🏆 **Top Driver**: {top['driver_name']} - Score: {top['overall_score']:.1f}\n"
                    f"📊 **Drivers Analyzed**: {len(drivers)}\n"
                    f"📈 **Avg Safety**: {sum(d['safety_score'] for d in drivers)/len(drivers):.1f}")

        elif qtype == "fuel_efficiency":
            vehicles = data.get("vehicles", [])
            if not vehicles:
                return "No fuel data available for this period."
            best = vehicles[-1] if vehicles else None
            worst = vehicles[0] if vehicles else None
            return (f"⛽ **Fuel Efficiency Report**\n"
                    f"🏆 Best: {best['kmpl']:.1f} km/l\n"
                    f"⚠️ Worst: {worst['kmpl']:.1f} km/l\n"
                    f"📊 Vehicles analyzed: {len(vehicles)}")

        elif qtype == "pending_approvals":
            return (f"⏳ **Pending Approvals**\n"
                    f"• Invoices: {data.get('pending_invoices', 0)}\n"
                    f"• Approvals: {data.get('pending_approvals', 0)}\n"
                    f"• Exceptions: {data.get('pending_exceptions', 0)}\n"
                    f"• **Total: {data.get('total_pending', 0)}**")

        elif qtype == "financial_summary":
            rec = data.get("receivables", {})
            return (f"💰 **Financial Summary ({data.get('period_days', 30)} days)**\n"
                    f"📥 Receivables: ₹{rec.get('total', 0):,.0f}\n"
                    f"✅ Paid: ₹{rec.get('paid', 0):,.0f}\n"
                    f"⏳ Outstanding: ₹{rec.get('outstanding', 0):,.0f}\n"
                    f"💵 Collections: ₹{data.get('collections', 0):,.0f}")

        elif qtype == "incidents":
            by_severity = data.get("by_severity", {})
            return (f"🚨 **Incidents ({data.get('total', 0)} total)**\n"
                    f"🔴 Critical: {by_severity.get('CRITICAL', 0)}\n"
                    f"🟠 High: {by_severity.get('HIGH', 0)}\n"
                    f"🟡 Medium: {by_severity.get('MEDIUM', 0)}")

        elif qtype == "inventory_alerts":
            return (f"📦 **Inventory Alerts**\n"
                    f"🔴 Open: {data.get('total_open', 0)}\n"
                    f"💥 Critical: {data.get('critical', 0)}\n"
                    f"📭 Out of Stock: {data.get('out_of_stock', 0)}")

        return "I can help with vehicle status, driver performance, trips, fuel efficiency, approvals, financials, incidents, and inventory. What would you like to know?"

    def _suggest_actions(self, query_info: dict, data: Any) -> list[str]:
        """Suggest follow-up actions."""
        qtype = query_info.get("type", "general")

        if qtype == "vehicle_status":
            return ["Check maintenance schedule", "View vehicles needing attention", "Schedule preventive maintenance"]
        elif qtype == "driver_performance":
            return ["View detailed scorecard", "Set up bonus for top performers", "Review safety training needs"]
        elif qtype == "fuel_efficiency":
            return ["Investigate low mileage vehicles", "Schedule fuel system check", "Review driver behavior"]
        elif qtype == "pending_approvals":
            return ["Review pending invoices", "Approve expense claims", "Resolve exceptions"]
        elif qtype == "incidents":
            return ["Assign roadside assistance", "Track resolution progress", "Update insurance claims"]
        elif qtype == "inventory_alerts":
            return ["Create purchase orders", "Transfer stock between workshops", "Review critical parts"]

        return ["Ask about vehicle status", "Check driver performance", "View fuel efficiency", "See pending approvals"]


# =============================================================================
# API Views for AI Services
# =============================================================================

class RouteCostEstimateView(APIView):
    """Estimate route cost for a transport order."""

    def post(self, request):
        tenant = getattr(request, "tenant", None)
        order_id = request.data.get("order_id")
        vehicle_id = request.data.get("vehicle_id")

        if not order_id:
            return Response({"error": "order_id required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            order = TransportOrder.objects.get(tenant=tenant, id=order_id)
        except TransportOrder.DoesNotExist:
            return Response({"error": "Order not found"}, status=status.HTTP_404_NOT_FOUND)

        vehicle = None
        if vehicle_id:
            try:
                vehicle = FleetVehicle.objects.get(tenant=tenant, id=vehicle_id)
            except FleetVehicle.DoesNotExist:
                return Response({"error": "Vehicle not found"}, status=status.HTTP_404_NOT_FOUND)

        estimator = RouteCostEstimator(tenant)
        estimate = estimator.estimate(order, vehicle)

        return Response({
            "origin": estimate.origin,
            "destination": estimate.destination,
            "distance_km": estimate.distance_km,
            "estimated_time_hours": estimate.estimated_time_hours,
            "cost_breakdown": {
                "fuel": float(estimate.fuel_cost),
                "toll": float(estimate.toll_cost),
                "driver": float(estimate.driver_cost),
                "maintenance": float(estimate.maintenance_cost),
                "overhead": float(estimate.overhead_cost),
                "total": float(estimate.total_cost),
            },
            "cost_per_km": float(estimate.cost_per_km),
            "cost_per_tonne_km": float(estimate.cost_per_tonne_km) if estimate.cost_per_tonne_km else None,
            "suggested_rate_per_km": float(estimate.suggested_rate_per_km),
            "suggested_rate_per_tonne": float(estimate.suggested_rate_per_tonne) if estimate.suggested_rate_per_tonne else None,
            "confidence_score": estimate.confidence_score,
            "assumptions": estimate.assumptions,
        })


class FuelAnomalyDetectionView(APIView):
    """Detect fuel anomalies for vehicles."""

    def post(self, request):
        tenant = getattr(request, "tenant", None)
        vehicle_id = request.data.get("vehicle_id")
        days = int(request.data.get("days", 30))
        all_vehicles = request.data.get("all_vehicles", False)

        detector = FuelTheftDetector(tenant)

        if all_vehicles:
            result = detector.analyze_all_vehicles(days)
            return Response(result)

        if not vehicle_id:
            return Response({"error": "vehicle_id required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            vehicle = FleetVehicle.objects.get(tenant=tenant, id=vehicle_id)
        except FleetVehicle.DoesNotExist:
            return Response({"error": "Vehicle not found"}, status=status.HTTP_404_NOT_FOUND)

        anomalies = detector.analyze_vehicle(vehicle, days)

        return Response({
            "vehicle_id": str(vehicle.id),
            "vehicle_reg": vehicle.registration_number,
            "period_days": days,
            "anomalies": [
                {
                    "type": a.anomaly_type,
                    "severity": a.severity,
                    "description": a.description,
                    "evidence": a.evidence,
                    "confidence": a.confidence,
                    "detected_at": a.detected_at.isoformat(),
                } for a in anomalies
            ],
        })


class OperationsCopilotView(APIView):
    """Natural language copilot for fleet operations."""

    def post(self, request):
        tenant = getattr(request, "tenant", None)
        question = request.data.get("question", "").strip()

        if not question:
            return Response({"error": "question required"}, status=status.HTTP_400_BAD_REQUEST)

        copilot = OperationsCopilot(tenant)
        response = copilot.ask(question)

        return Response({
            "question": question,
            "answer": response.answer,
            "data": response.data,
            "query_type": response.query_type,
            "confidence": response.confidence,
            "suggested_actions": response.suggested_actions,
        })


# Add to imports
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status