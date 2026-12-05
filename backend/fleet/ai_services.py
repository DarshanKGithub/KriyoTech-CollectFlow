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
import urllib.error
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from approvals.models import ApprovalStep
from fleet_billing.models import TransportCollection
from fleet_vehicles.models import Incident

from .models import (
    DriverScoreCard,
    FleetDriver,
    FleetTrip,
    FleetVehicle,
    TransportOrder,
    TripExpenseLine,
)

logger = logging.getLogger('fleet.ai')


# =============================================================================
# Configuration
# =============================================================================


@dataclass
class AIConfig:
    nvidia_api_key: str = ''
    nvidia_model: str = 'nvidia/nemotron-3-ultra-550b-a55b'
    use_local_llm: bool = False
    local_llm_url: str = 'http://localhost:11434'

    @classmethod
    def from_env(cls) -> AIConfig:
        return cls(
            nvidia_api_key=os.environ.get('NVIDIA_API_KEY', '').strip(),
            nvidia_model=os.environ.get('NVIDIA_MODEL', '').strip() or cls.nvidia_model,
            use_local_llm=os.environ.get('AI_USE_LOCAL_LLM', 'false').lower() == 'true',
            local_llm_url=os.environ.get('AI_LOCAL_LLM_URL', 'http://localhost:11434').rstrip('/'),
        )


# =============================================================================
# LLM Client
# =============================================================================


class LLMClient:
    """Unified LLM client supporting NVIDIA Nemotron and local LLMs."""

    def __init__(self, config: AIConfig):
        self._cfg = config

    def complete(self, prompt: str, system_prompt: str = '', max_tokens: int = 2000, temperature: float = 0.1) -> str:
        """Generate completion from LLM."""
        if self._cfg.use_local_llm:
            return self._local_complete(prompt, system_prompt, max_tokens, temperature)
        elif self._cfg.nvidia_api_key:
            return self._nvidia_complete(prompt, system_prompt, max_tokens, temperature)
        else:
            raise ValueError('No LLM provider configured')

    def _nvidia_complete(self, prompt: str, system_prompt: str, max_tokens: int, temperature: float) -> str:
        return self.complete_nvidia_chat(
            [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': prompt},
            ],
            max_tokens=max_tokens,
            temperature=temperature,
        )

    def complete_nvidia_chat(
        self, messages: list[dict[str, str]], *, max_tokens: int = 1200, temperature: float = 0.2
    ) -> str:
        if not self._cfg.nvidia_api_key:
            raise ValueError('NVIDIA API key is not configured')
        payload = {
            'model': self._cfg.nvidia_model,
            'messages': messages,
            'max_tokens': max_tokens,
            'temperature': temperature,
        }
        if self._cfg.nvidia_model.startswith('nvidia/nemotron-3-'):
            payload['chat_template_kwargs'] = {'enable_thinking': False}
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            'https://integrate.api.nvidia.com/v1/chat/completions',
            data=data,
            headers={
                'Authorization': f'Bearer {self._cfg.nvidia_api_key}',
                'Content-Type': 'application/json',
            },
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                return result['choices'][0]['message']['content']
        except Exception as exc:
            logger.error('NVIDIA completion failed: %s', exc)
            raise

    def _local_complete(self, prompt: str, system_prompt: str, max_tokens: int, temperature: float) -> str:
        """Call local LLM (Ollama, etc.)."""
        payload = {
            'model': 'llama3',  # Default
            'prompt': f'{system_prompt}\n\n{prompt}',
            'stream': False,
            'options': {
                'num_predict': max_tokens,
                'temperature': temperature,
            },
        }
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            f'{self._cfg.local_llm_url}/api/generate',
            data=data,
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                return result.get('response', '')
        except Exception as exc:
            logger.error('Local LLM completion failed: %s', exc)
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
        overhead_cost = self._estimate_overhead(
            total_direct_cost=fuel_cost + toll_cost + driver_cost + maintenance_cost
        )

        total_cost = fuel_cost + toll_cost + driver_cost + maintenance_cost + overhead_cost
        cost_per_km = (total_cost / Decimal(str(max(distance, 1)))).quantize(Decimal('0.01'))

        # Suggested rate with margin
        margin = Decimal('0.25')  # 25% margin
        suggested_rate = (cost_per_km * (Decimal('1') + margin)).quantize(Decimal('0.01'))

        # Per tonne if weight known
        cost_per_tonne_km = None
        suggested_rate_per_tonne = None
        if order.load_quantity and order.load_quantity > 0:
            cost_per_tonne_km = (cost_per_km / order.load_quantity).quantize(Decimal('0.01'))
            suggested_rate_per_tonne = (suggested_rate / order.load_quantity).quantize(Decimal('0.01'))

        # Confidence based on historical data availability
        confidence = min(len(historical_data) / 10, 1.0) * 0.7 + 0.3

        assumptions = [
            f'Distance: {distance:.0f} km (estimated)',
            f'Fuel efficiency: {vehicle.expected_km_per_litre if vehicle else "4.0"} km/l',
            f'Fuel price: ₹{self._get_current_fuel_price():.2f}/litre',
            f'Driver rate: ₹{self._get_driver_rate_per_hour():.0f}/hour',
            f'Maintenance: ₹{Decimal("2.50")}/km',
            'Overhead: 15% of direct costs',
            'Margin: 25%',
        ]

        breakdown = {
            'fuel': fuel_cost,
            'toll': toll_cost,
            'driver': driver_cost,
            'maintenance': maintenance_cost,
            'overhead': overhead_cost,
            'total': total_cost,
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
            status='COMPLETED',
        ).select_related('vehicle', 'order')

        if vehicle:
            trips = trips.filter(vehicle_type=vehicle.vehicle_type)

        return list(trips[:50])

    def _estimate_distance(self, order: TransportOrder) -> float:
        """Estimate distance between origin and destination."""
        # In production, use Google Maps or OSRM
        # For now, use coordinates if available
        if (
            order.origin_latitude
            and order.origin_longitude
            and order.destination_latitude
            and order.destination_longitude
        ):
            return self._haversine_distance(
                float(order.origin_latitude),
                float(order.origin_longitude),
                float(order.destination_latitude),
                float(order.destination_longitude),
            )

        # Fallback: rough estimate based on known routes
        known_routes = {
            ('Mumbai', 'Delhi'): 1400,
            ('Mumbai', 'Bangalore'): 980,
            ('Delhi', 'Bangalore'): 2100,
            ('Chennai', 'Bangalore'): 350,
            ('Kolkata', 'Mumbai'): 1950,
            ('Hyderabad', 'Chennai'): 620,
        }

        for (o, d), dist in known_routes.items():
            if o.lower() in order.origin.lower() and d.lower() in order.destination.lower():
                return float(dist)

        # Default: assume 500 km
        return 500.0

    def _haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        from math import atan2, cos, radians, sin, sqrt

        R = 6371.0
        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
        c = 2 * atan2(sqrt(a), sqrt(1 - a))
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
        return (litres_needed * fuel_price).quantize(Decimal('0.01'))

    def _get_current_fuel_price(self) -> float:
        """Get current diesel price. In production, integrate with fuel price API."""
        return 92.50  # ₹/litre

    def _estimate_toll_cost(self, origin: str, destination: str) -> Decimal:
        """Estimate toll costs for route."""
        # In production, use toll API
        distance = self._estimate_distance_rough(origin, destination)
        # Rough estimate: ₹1.5-2.5 per km on highways
        toll_per_km = Decimal('2.00')
        return (Decimal(str(distance)) * toll_per_km).quantize(Decimal('0.01'))

    def _estimate_distance_rough(self, origin: str, destination: str) -> float:
        return self._estimate_distance(TransportOrder(origin=origin, destination=destination))

    def _estimate_driver_cost(self, hours: float) -> Decimal:
        rate_per_hour = Decimal(str(self._get_driver_rate_per_hour()))
        return (Decimal(str(hours)) * rate_per_hour).quantize(Decimal('0.01'))

    def _get_driver_rate_per_hour(self) -> float:
        return 150.0  # ₹/hour

    def _estimate_maintenance_cost(self, distance_km: float, vehicle: FleetVehicle = None) -> Decimal:
        maintenance_per_km = Decimal('2.50')  # ₹/km
        return (Decimal(str(distance_km)) * maintenance_per_km).quantize(Decimal('0.01'))

    def _estimate_overhead(self, total_direct_cost: Decimal) -> Decimal:
        overhead_pct = Decimal('0.15')  # 15%
        return (total_direct_cost * overhead_pct).quantize(Decimal('0.01'))

    def compare_quotes(self, order: TransportOrder, external_quotes: list[dict]) -> dict:
        """Compare external quotes with AI estimate."""
        estimate = self.estimate(order)

        comparisons = []
        for quote in external_quotes:
            quoted_rate = Decimal(str(quote.get('rate_per_km', 0)))
            difference = quote['rate_per_km'] - float(estimate.suggested_rate_per_km)
            pct_diff = (Decimal(str(difference)) / estimate.suggested_rate_per_km * Decimal('100')).quantize(
                Decimal('0.1')
            )

            comparisons.append(
                {
                    'provider': quote.get('provider', 'Unknown'),
                    'quoted_rate': float(quoted_rate),
                    'ai_rate': float(estimate.suggested_rate_per_km),
                    'difference_pct': float(pct_diff),
                    'recommendation': 'ACCEPT'
                    if quoted_rate <= estimate.suggested_rate_per_km * Decimal('1.05')
                    else 'NEGOTIATE',
                }
            )

        return {
            'ai_estimate': {
                'suggested_rate_per_km': float(estimate.suggested_rate_per_km),
                'total_cost': float(estimate.total_cost),
                'confidence': estimate.confidence_score,
            },
            'comparisons': comparisons,
            'recommendation': 'Use AI estimate as baseline for negotiations',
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
        fuel_expenses = (
            TripExpenseLine.objects.filter(
                tenant=self.tenant,
                trip__vehicle=vehicle,
                category=TripExpenseLine.Category.FUEL,
                incurred_at__gte=start_date.date(),
                incurred_at__lte=end_date.date(),
            )
            .select_related('trip')
            .order_by('incurred_at')
        )

        if not fuel_expenses.exists():
            return anomalies

        # Get GPS distance for same period
        trips = FleetTrip.objects.filter(
            tenant=self.tenant,
            vehicle=vehicle,
            starts_at__gte=timezone.now() - timedelta(days=days),
            status='COMPLETED',
        ).order_by('starts_at')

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
                anomalies.append(
                    FuelAnomaly(
                        vehicle_id=str(vehicle.id),
                        vehicle_reg=vehicle.registration_number,
                        anomaly_type='MILEAGE_MISMATCH',
                        severity='HIGH' if variance_pct > 50 else 'MEDIUM',
                        description=f'Actual mileage {actual_kmpl:.1f} km/l vs expected {expected_kmpl:.1f} km/l ({variance_pct:.1f}% variance)',
                        evidence={
                            'actual_kmpl': round(actual_kmpl, 2),
                            'expected_kmpl': expected_kmpl,
                            'variance_pct': round(variance_pct, 1),
                            'gps_km': gps_km,
                            'total_litres': float(total_litres),
                        },
                        detected_at=timezone.now(),
                        confidence=min(variance_pct / 100, 1.0),
                        estimated_loss=None,
                    )
                )

        return anomalies

    def _check_fuel_rate_anomalies(self, fuel_expenses) -> list:
        """Check for unusual fuel rates."""
        anomalies = []
        market_rate = Decimal('92.50')  # Would come from API

        for expense in fuel_expenses:
            if expense.rate_per_litre and expense.rate_per_litre > 0:
                variance = (expense.rate_per_litre - market_rate) / market_rate * 100
                if abs(variance) > 20:  # 20% variance
                    anomalies.append(
                        FuelAnomaly(
                            vehicle_id='',  # Would be filled from trip
                            vehicle_reg='',
                            anomaly_type='RATE_ANOMALY',
                            severity='MEDIUM' if abs(variance) < 50 else 'HIGH',
                            description=f'Fuel rate ₹{expense.rate_per_litre:.2f}/l vs market ₹{market_rate:.2f}/l ({variance:.1f}% variance)',
                            evidence={
                                'charged_rate': float(expense.rate_per_litre),
                                'market_rate': float(market_rate),
                                'variance_pct': float(variance),
                                'station': expense.payee,
                                'date': str(expense.incurred_at),
                            },
                            detected_at=timezone.now(),
                            confidence=min(abs(variance) / 100, 1.0),
                            estimated_loss=None,
                        )
                    )

        return anomalies

    def _check_odometer_tampering(self, vehicle: FleetVehicle, fuel_expenses, trips) -> list:
        """Check for odometer tampering (rollbacks or jumps)."""
        anomalies = []

        # Get odometer readings from fuel expenses
        readings = []
        for expense in fuel_expenses:
            if expense.odometer_km:
                readings.append(
                    {
                        'date': expense.incurred_at,
                        'odometer': expense.odometer_km,
                        'trip': expense.trip,
                    }
                )

        # Also check trip end odometers
        for trip in trips:
            if trip.end_odometer:
                readings.append(
                    {
                        'date': trip.ends_at.date() if trip.ends_at else trip.starts_at.date(),
                        'odometer': trip.end_odometer,
                        'trip': trip,
                    }
                )

        readings.sort(key=lambda x: x['date'])

        for i in range(1, len(readings)):
            prev = readings[i - 1]
            curr = readings[i]
            diff = curr['odometer'] - prev['odometer']
            days_diff = (curr['date'] - prev['date']).days

            if diff < 0:
                # Odometer rollback
                anomalies.append(
                    FuelAnomaly(
                        vehicle_id=str(vehicle.id),
                        vehicle_reg=vehicle.registration_number,
                        anomaly_type='ODOMETER_TAMPERING',
                        severity='CRITICAL',
                        description=f'Odometer rollback detected: {prev["odometer"]} → {curr["odometer"]} ({-diff} km rollback)',
                        evidence={
                            'previous_odometer': float(prev['odometer']),
                            'current_odometer': float(curr['odometer']),
                            'rollback_km': float(-diff),
                            'previous_date': str(prev['date']),
                            'current_date': str(curr['date']),
                        },
                        detected_at=timezone.now(),
                        confidence=0.95,
                        estimated_loss=None,
                    )
                )
            elif diff > 5000 and days_diff < 7:
                # Unrealistic jump (>5000 km in a week)
                anomalies.append(
                    FuelAnomaly(
                        vehicle_id=str(vehicle.id),
                        vehicle_reg=vehicle.registration_number,
                        anomaly_type='ODOMETER_TAMPERING',
                        severity='HIGH',
                        description=f'Odometer jump: {prev["odometer"]} → {curr["odometer"]} (+{diff} km in {days_diff} days)',
                        evidence={
                            'previous_odometer': float(prev['odometer']),
                            'current_odometer': float(curr['odometer']),
                            'jump_km': float(diff),
                            'days_diff': days_diff,
                        },
                        detected_at=timezone.now(),
                        confidence=0.8,
                        estimated_loss=None,
                    )
                )

        return anomalies

    def _check_fuel_theft_patterns(self, vehicle: FleetVehicle, fuel_expenses, trips) -> list:
        """Detect fuel theft patterns (sudden consumption spikes)."""
        anomalies = []

        # Group by week
        weekly_data = defaultdict(lambda: {'litres': Decimal('0'), 'km': 0, 'cost': Decimal('0')})

        for expense in fuel_expenses:
            week_start = expense.incurred_at - timedelta(days=expense.incurred_at.weekday())
            weekly_data[week_start]['litres'] += expense.quantity_litres or Decimal('0')
            weekly_data[week_start]['cost'] += expense.amount or Decimal('0')

        for trip in FleetTrip.objects.filter(
            tenant=self.tenant,
            vehicle=vehicle,
            starts_at__gte=timezone.now() - timedelta(days=30),
            status='COMPLETED',
        ):
            week_start = trip.starts_at.date() - timedelta(days=trip.starts_at.weekday())
            weekly_data[week_start]['km'] += trip.distance_km or 0

        # Check for weeks with high fuel but low km
        for week_start, data in weekly_data.items():
            if data['litres'] > 0 and data['km'] > 0:
                kmpl = data['km'] / data['litres']
                if kmpl < 2.0:  # Very low mileage
                    anomalies.append(
                        FuelAnomaly(
                            vehicle_id=str(vehicle.id),
                            vehicle_reg=vehicle.registration_number,
                            anomaly_type='THEFT',
                            severity='HIGH',
                            description=f'Week {week_start}: Very low mileage {kmpl:.1f} km/l (possible fuel theft/siphoning)',
                            evidence={
                                'week': str(week_start),
                                'kmpl': round(kmpl, 1),
                                'litres': float(data['litres']),
                                'km': data['km'],
                                'cost': float(data['cost']),
                            },
                            detected_at=timezone.now(),
                            confidence=0.7,
                            estimated_loss=(data['litres'] * Decimal('92.50')) * Decimal('0.3'),  # Estimate 30% loss
                        )
                    )

        return anomalies

    def analyze_all_vehicles(self, days: int = 30) -> dict:
        """Analyze all active vehicles."""
        vehicles = FleetVehicle.objects.filter(tenant=self.tenant, is_active=True)
        all_anomalies = []
        vehicle_summaries = []

        for vehicle in vehicles:
            anomalies = self.analyze_vehicle(vehicle, days)
            all_anomalies.extend(anomalies)

            vehicle_summaries.append(
                {
                    'vehicle_id': str(vehicle.id),
                    'registration': vehicle.registration_number,
                    'anomaly_count': len(anomalies),
                    'critical_count': len([a for a in anomalies if a.severity == 'CRITICAL']),
                    'high_count': len([a for a in anomalies if a.severity == 'HIGH']),
                }
            )

        # Sort by total anomalies
        vehicle_summaries.sort(key=lambda x: x['anomaly_count'], reverse=True)

        return {
            'total_anomalies': len(all_anomalies),
            'critical_count': len([a for a in all_anomalies if a.severity == 'CRITICAL']),
            'high_count': len([a for a in all_anomalies if a.severity == 'HIGH']),
            'medium_count': len([a for a in all_anomalies if a.severity == 'MEDIUM']),
            'vehicles_analyzed': len(vehicle_summaries),
            'top_anomalous_vehicles': vehicle_summaries[:10],
            'all_anomalies': [
                {
                    'vehicle': a.vehicle_reg,
                    'type': a.anomaly_type,
                    'severity': a.severity,
                    'description': a.description,
                    'confidence': a.confidence,
                    'detected_at': a.detected_at.isoformat(),
                }
                for a in all_anomalies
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
            'get_vehicle_status': {
                'description': 'Get status of vehicles (active, maintenance, location)',
                'parameters': {'filters': 'object'},
            },
            'get_driver_performance': {
                'description': 'Get driver scorecards and safety metrics',
                'parameters': {'period': 'string', 'driver_id': 'string'},
            },
            'get_trip_status': {
                'description': 'Get active/completed trip status',
                'parameters': {'trip_id': 'string', 'status': 'string'},
            },
            'get_fuel_efficiency': {
                'description': 'Get fuel efficiency by vehicle/driver',
                'parameters': {'vehicle_id': 'string', 'period_days': 'integer'},
            },
            'get_pending_approvals': {
                'description': 'Get pending approvals (invoices, expenses, maintenance)',
                'parameters': {},
            },
            'get_financial_summary': {
                'description': 'Get financial summary (receivables, payables, revenue)',
                'parameters': {'period': 'string'},
            },
            'get_incidents': {
                'description': 'Get recent incidents and breakdowns',
                'parameters': {'days': 'integer', 'status': 'string'},
            },
            'get_inventory_alerts': {
                'description': 'Get low stock and critical part alerts',
                'parameters': {},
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
            query_type=query_info.get('type', 'general'),
            confidence=0.85,
            suggested_actions=self._suggest_actions(query_info, data),
            sql_query=query_info.get('sql'),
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

        prompt = f'Question: {question}'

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

        if any(kw in q for kw in ['vehicle', 'truck', 'location', 'where is', 'status']):
            return {'type': 'vehicle_status', 'parameters': {}, 'confidence': 0.7}
        elif any(kw in q for kw in ['driver', 'scorecard', 'safety', 'bonus', 'performance']):
            return {'type': 'driver_performance', 'parameters': {}, 'confidence': 0.7}
        elif any(kw in q for kw in ['trip', 'shipment', 'delivery', 'lr', 'lorry receipt']):
            return {'type': 'trip_status', 'parameters': {}, 'confidence': 0.7}
        elif any(kw in q for kw in ['fuel', 'mileage', 'efficiency', 'kmpl', 'consumption']):
            return {'type': 'fuel_efficiency', 'parameters': {}, 'confidence': 0.7}
        elif any(kw in q for kw in ['approval', 'approve', 'pending', 'invoice', 'expense']):
            return {'type': 'pending_approvals', 'parameters': {}, 'confidence': 0.7}
        elif any(kw in q for kw in ['revenue', 'receivable', 'payable', 'financial', 'cost', 'profit']):
            return {'type': 'financial_summary', 'parameters': {}, 'confidence': 0.7}
        elif any(kw in q for kw in ['breakdown', 'accident', 'incident', 'sos', 'emergency']):
            return {'type': 'incidents', 'parameters': {}, 'confidence': 0.7}
        elif any(kw in q for kw in ['stock', 'inventory', 'part', 'low stock', 'alert']):
            return {'type': 'inventory_alerts', 'parameters': {}, 'confidence': 0.7}
        else:
            return {'type': 'general', 'parameters': {}, 'confidence': 0.5}

    def _execute_tool(self, query_info: dict) -> Any:
        """Execute the appropriate tool based on query type."""
        qtype = query_info.get('type', 'general')
        params = query_info.get('parameters', {})

        if qtype == 'vehicle_status':
            return self._get_vehicle_status(params)
        elif qtype == 'driver_performance':
            return self._get_driver_performance(params)
        elif qtype == 'trip_status':
            return self._get_trip_status(params)
        elif qtype == 'fuel_efficiency':
            return self._get_fuel_efficiency(params)
        elif qtype == 'pending_approvals':
            return self._get_pending_approvals(params)
        elif qtype == 'financial_summary':
            return self._get_financial_summary(params)
        elif qtype == 'incidents':
            return self._get_incidents(params)
        elif qtype == 'inventory_alerts':
            return self._get_inventory_alerts(params)
        else:
            return {
                'message': 'I can help with vehicle status, driver performance, trips, fuel, approvals, financials, incidents, and inventory.'
            }

    def _get_vehicle_status(self, params: dict) -> dict:
        vehicles = FleetVehicle.objects.filter(tenant=self.tenant).select_related('vehicle_type')
        if params.get('status'):
            vehicles = vehicles.filter(status=params['status'])

        data = []
        for v in vehicles[:50]:
            data.append(
                {
                    'id': str(v.id),
                    'registration': v.registration_number,
                    'type': v.vehicle_type,
                    'status': v.status,
                    'capacity': str(v.capacity) if v.capacity else None,
                }
            )

        return {
            'total': vehicles.count(),
            'vehicles': data,
            'summary': {
                'active': vehicles.filter(status='ACTIVE').count(),
                'maintenance': vehicles.filter(status='MAINTENANCE').count(),
                'inactive': vehicles.filter(status='INACTIVE').count(),
            },
        }

    def _get_driver_performance(self, params: dict) -> dict:
        period = params.get('period', 'MONTHLY')
        driver_id = params.get('driver_id')

        scorecards = DriverScoreCard.objects.filter(tenant=self.tenant, period=period).select_related('driver')

        if driver_id:
            scorecards = scorecards.filter(driver_id=driver_id)

        data = []
        for sc in scorecards.order_by('-overall_score')[:20]:
            data.append(
                {
                    'driver_id': str(sc.driver_id),
                    'driver_name': sc.driver.name,
                    'overall_score': float(sc.overall_score),
                    'safety_score': float(sc.safety_score),
                    'fuel_kmpl': float(sc.fuel_efficiency_kmpl),
                    'on_time_rate': float(sc.on_time_delivery_rate),
                    'rating': sc.rating,
                    'bonus_eligible': sc.bonus_eligible,
                    'bonus_amount': float(sc.bonus_amount),
                }
            )

        return {'period': period, 'drivers': data}

    def _get_trip_status(self, params: dict) -> dict:
        trip_id = params.get('trip_id')
        status = params.get('status')

        trips = FleetTrip.objects.filter(tenant=self.tenant).select_related('vehicle', 'driver', 'order')

        if trip_id:
            trips = trips.filter(id=trip_id)
        if status:
            trips = trips.filter(status=status)

        data = []
        for t in trips[:20]:
            data.append(
                {
                    'id': str(t.id),
                    'trip_number': t.trip_number,
                    'vehicle': t.vehicle.registration_number if t.vehicle else None,
                    'driver': t.driver.name if t.driver else None,
                    'origin': t.origin,
                    'destination': t.destination,
                    'status': t.status,
                    'starts_at': t.starts_at.isoformat() if t.starts_at else None,
                    'ends_at': t.ends_at.isoformat() if t.ends_at else None,
                }
            )

        return {'trips': data, 'total': trips.count()}

    def _get_fuel_efficiency(self, params: dict) -> dict:
        vehicle_id = params.get('vehicle_id')
        days = params.get('period_days', 30)

        start_date = timezone.now() - timedelta(days=days)

        trips = FleetTrip.objects.filter(
            tenant=self.tenant,
            starts_at__gte=timezone.now() - timedelta(days=days),
            status='COMPLETED',
        ).select_related('vehicle')

        if vehicle_id:
            trips = trips.filter(vehicle_id=vehicle_id)

        fuel_expenses = TripExpenseLine.objects.filter(
            tenant=self.tenant,
            trip__in=trips,
            category='FUEL',
        ).select_related('trip', 'trip__vehicle')

        # Aggregate by vehicle
        vehicle_stats = defaultdict(lambda: {'km': 0, 'litres': Decimal('0'), 'cost': Decimal('0'), 'trips': 0})

        for trip in trips:
            if trip.distance_km:
                vehicle_stats[trip.vehicle_id]['km'] += trip.distance_km
                vehicle_stats[trip.vehicle_id]['trips'] += 1

        for exp in fuel_expenses:
            v_id = exp.trip.vehicle_id
            if exp.quantity_litres:
                vehicle_stats[v_id]['litres'] += exp.quantity_litres
            vehicle_stats[v_id]['cost'] += exp.amount or Decimal('0')

        results = []
        for v_id, stats in vehicle_stats.items():
            if stats['litres'] > 0:
                kmpl = stats['km'] / stats['litres']
                results.append(
                    {
                        'vehicle_id': str(v_id),
                        'km': stats['km'],
                        'litres': float(stats['litres']),
                        'kmpl': round(stats['km'] / stats['litres'], 2),
                        'cost': float(stats['cost']),
                        'trips': stats['trips'],
                    }
                )

        results.sort(key=lambda x: x['kmpl'])
        return {'period_days': days, 'vehicles': results}

    def _get_pending_approvals(self, params: dict) -> dict:
        from exceptions_app.models import InvoiceException
        from invoices.models import Invoice

        pending_invoices = Invoice.objects.filter(tenant=self.tenant, status__in=['DRAFT', 'PENDING_APPROVAL']).count()

        pending_approvals = ApprovalStep.objects.filter(tenant=self.tenant, status=ApprovalStep.Status.PENDING).count()

        pending_exceptions = InvoiceException.objects.filter(
            tenant=self.tenant, status__in=['OPEN', 'UNDER_REVIEW']
        ).count()

        return {
            'pending_invoices': pending_invoices,
            'pending_approvals': pending_approvals,
            'pending_exceptions': pending_exceptions,
            'total_pending': pending_invoices + pending_approvals + pending_exceptions,
        }

    def _get_financial_summary(self, params: dict) -> dict:
        from invoices.models import Invoice
        from payments.models import Payment

        period_days = int(params.get('period', '30'))
        start_date = timezone.now() - timedelta(days=period_days)

        # Receivables
        receivables = Invoice.objects.filter(
            tenant=self.tenant,
            invoice_date__gte=start_date.date(),
            status__in=['ISSUED', 'PARTIALLY_PAID'],
        ).aggregate(
            total=Sum('invoice_total'),
            paid=Sum('paid_amount'),
        )

        # Collections
        collections = Payment.objects.filter(
            tenant=self.tenant,
            paid_at__gte=start_date.date(),
        ).aggregate(total=Sum('amount'))

        return {
            'period_days': period_days,
            'receivables': {
                'total': float(receivables['total'] or 0),
                'paid': float(receivables['paid'] or 0),
                'outstanding': float((receivables['total'] or 0) - (receivables['paid'] or 0)),
            },
            'collections': float(collections['total'] or 0),
        }

    def _get_incidents(self, params: dict) -> dict:
        days = params.get('days', 30)
        status = params.get('status')

        start_date = timezone.now() - timedelta(days=days)
        incidents = Incident.objects.filter(tenant=self.tenant, occurred_at__gte=start_date).select_related(
            'vehicle', 'driver'
        )

        if status:
            incidents = incidents.filter(status=status)

        data = []
        for inc in incidents[:30]:
            data.append(
                {
                    'id': str(inc.id),
                    'type': inc.incident_type,
                    'severity': inc.severity,
                    'status': inc.status,
                    'vehicle': inc.vehicle.registration_number if inc.vehicle else None,
                    'driver': inc.driver.name if inc.driver else None,
                    'occurred_at': inc.occurred_at.isoformat(),
                    'description': inc.description[:100],
                }
            )

        return {
            'total': incidents.count(),
            'by_type': {
                'ACCIDENT': incidents.filter(incident_type='ACCIDENT').count(),
                'BREAKDOWN': incidents.filter(incident_type='BREAKDOWN').count(),
                'FLAT_TYRE': incidents.filter(incident_type='FLAT_TYRE').count(),
            },
            'by_severity': {
                'CRITICAL': incidents.filter(severity='CRITICAL').count(),
                'HIGH': incidents.filter(severity='HIGH').count(),
                'MEDIUM': incidents.filter(severity='MEDIUM').count(),
            },
            'incidents': data,
        }

    def _get_inventory_alerts(self, params: dict) -> dict:
        from fleet.models import StockAlert

        alerts = StockAlert.objects.filter(tenant=self.tenant, status='OPEN').select_related('workshop', 'part')

        data = []
        for alert in alerts[:30]:
            data.append(
                {
                    'id': str(alert.id),
                    'workshop': alert.workshop.name,
                    'part': alert.part.name,
                    'part_number': alert.part.part_number,
                    'type': alert.alert_type,
                    'current_qty': float(alert.current_quantity),
                    'threshold': float(alert.threshold_quantity),
                }
            )

        return {
            'total_open': alerts.count(),
            'critical': alerts.filter(alert_type='CRITICAL_PART').count(),
            'out_of_stock': alerts.filter(alert_type='OUT_OF_STOCK').count(),
            'alerts': data,
        }

    def _generate_answer(self, question: str, query_info: dict, data: Any) -> str:
        """Generate natural language answer from data."""
        system_prompt = """You are a helpful fleet operations assistant. 
Generate a concise, actionable answer based on the data provided.
Be specific with numbers and highlight key insights.
Keep it professional and easy to read."""

        prompt = f'Question: {question}\n\nData: {json.dumps(data, default=str)}\n\nProvide a clear answer:'

        try:
            return self.llm.complete(prompt, system_prompt, max_tokens=500, temperature=0.2)
        except Exception:
            # Fallback to template-based response
            return self._template_answer(query_info.get('type', 'general'), data)

    def _template_answer(self, qtype: str, data: Any) -> str:
        """Template-based answer generation."""
        if qtype == 'vehicle_status':
            summary = data.get('summary', {})
            return (
                f'📊 **Vehicle Status Summary**\n'
                f'• Active: {summary.get("active", 0)}\n'
                f'• In Maintenance: {summary.get("maintenance", 0)}\n'
                f'• Inactive: {summary.get("inactive", 0)}\n'
                f'• Total: {data.get("total", 0)}'
            )

        elif qtype == 'driver_performance':
            drivers = data.get('drivers', [])
            if not drivers:
                return 'No driver scorecards found for this period.'
            top = drivers[0] if drivers else None
            return (
                f'🏆 **Top Driver**: {top["driver_name"]} - Score: {top["overall_score"]:.1f}\n'
                f'📊 **Drivers Analyzed**: {len(drivers)}\n'
                f'📈 **Avg Safety**: {sum(d["safety_score"] for d in drivers) / len(drivers):.1f}'
            )

        elif qtype == 'fuel_efficiency':
            vehicles = data.get('vehicles', [])
            if not vehicles:
                return 'No fuel data available for this period.'
            best = vehicles[-1] if vehicles else None
            worst = vehicles[0] if vehicles else None
            return (
                f'⛽ **Fuel Efficiency Report**\n'
                f'🏆 Best: {best["kmpl"]:.1f} km/l\n'
                f'⚠️ Worst: {worst["kmpl"]:.1f} km/l\n'
                f'📊 Vehicles analyzed: {len(vehicles)}'
            )

        elif qtype == 'pending_approvals':
            return (
                f'⏳ **Pending Approvals**\n'
                f'• Invoices: {data.get("pending_invoices", 0)}\n'
                f'• Approvals: {data.get("pending_approvals", 0)}\n'
                f'• Exceptions: {data.get("pending_exceptions", 0)}\n'
                f'• **Total: {data.get("total_pending", 0)}**'
            )

        elif qtype == 'financial_summary':
            rec = data.get('receivables', {})
            return (
                f'💰 **Financial Summary ({data.get("period_days", 30)} days)**\n'
                f'📥 Receivables: ₹{rec.get("total", 0):,.0f}\n'
                f'✅ Paid: ₹{rec.get("paid", 0):,.0f}\n'
                f'⏳ Outstanding: ₹{rec.get("outstanding", 0):,.0f}\n'
                f'💵 Collections: ₹{data.get("collections", 0):,.0f}'
            )

        elif qtype == 'incidents':
            by_severity = data.get('by_severity', {})
            return (
                f'🚨 **Incidents ({data.get("total", 0)} total)**\n'
                f'🔴 Critical: {by_severity.get("CRITICAL", 0)}\n'
                f'🟠 High: {by_severity.get("HIGH", 0)}\n'
                f'🟡 Medium: {by_severity.get("MEDIUM", 0)}'
            )

        elif qtype == 'inventory_alerts':
            return (
                f'📦 **Inventory Alerts**\n'
                f'🔴 Open: {data.get("total_open", 0)}\n'
                f'💥 Critical: {data.get("critical", 0)}\n'
                f'📭 Out of Stock: {data.get("out_of_stock", 0)}'
            )

        return 'I can help with vehicle status, driver performance, trips, fuel efficiency, approvals, financials, incidents, and inventory. What would you like to know?'

    def _suggest_actions(self, query_info: dict, data: Any) -> list[str]:
        """Suggest follow-up actions."""
        qtype = query_info.get('type', 'general')

        if qtype == 'vehicle_status':
            return ['Check maintenance schedule', 'View vehicles needing attention', 'Schedule preventive maintenance']
        elif qtype == 'driver_performance':
            return ['View detailed scorecard', 'Set up bonus for top performers', 'Review safety training needs']
        elif qtype == 'fuel_efficiency':
            return ['Investigate low mileage vehicles', 'Schedule fuel system check', 'Review driver behavior']
        elif qtype == 'pending_approvals':
            return ['Review pending invoices', 'Approve expense claims', 'Resolve exceptions']
        elif qtype == 'incidents':
            return ['Assign roadside assistance', 'Track resolution progress', 'Update insurance claims']
        elif qtype == 'inventory_alerts':
            return ['Create purchase orders', 'Transfer stock between workshops', 'Review critical parts']

        return ['Ask about vehicle status', 'Check driver performance', 'View fuel efficiency', 'See pending approvals']


# =============================================================================
# API Views for AI Services
# =============================================================================


class RouteCostEstimateView(APIView):
    """Estimate route cost for a transport order."""

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        order_id = request.data.get('order_id')
        vehicle_id = request.data.get('vehicle_id')

        if not order_id:
            return Response({'error': 'order_id required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            order = TransportOrder.objects.get(tenant=tenant, id=order_id)
        except TransportOrder.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)

        vehicle = None
        if vehicle_id:
            try:
                vehicle = FleetVehicle.objects.get(tenant=tenant, id=vehicle_id)
            except FleetVehicle.DoesNotExist:
                return Response({'error': 'Vehicle not found'}, status=status.HTTP_404_NOT_FOUND)

        estimator = RouteCostEstimator(tenant)
        estimate = estimator.estimate(order, vehicle)

        return Response(
            {
                'origin': estimate.origin,
                'destination': estimate.destination,
                'distance_km': estimate.distance_km,
                'estimated_time_hours': estimate.estimated_time_hours,
                'cost_breakdown': {
                    'fuel': float(estimate.fuel_cost),
                    'toll': float(estimate.toll_cost),
                    'driver': float(estimate.driver_cost),
                    'maintenance': float(estimate.maintenance_cost),
                    'overhead': float(estimate.overhead_cost),
                    'total': float(estimate.total_cost),
                },
                'cost_per_km': float(estimate.cost_per_km),
                'cost_per_tonne_km': float(estimate.cost_per_tonne_km) if estimate.cost_per_tonne_km else None,
                'suggested_rate_per_km': float(estimate.suggested_rate_per_km),
                'suggested_rate_per_tonne': float(estimate.suggested_rate_per_tonne)
                if estimate.suggested_rate_per_tonne
                else None,
                'confidence_score': estimate.confidence_score,
                'assumptions': estimate.assumptions,
            }
        )


class FuelAnomalyDetectionView(APIView):
    """Detect fuel anomalies for vehicles."""

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        vehicle_id = request.data.get('vehicle_id')
        days = int(request.data.get('days', 30))
        all_vehicles = request.data.get('all_vehicles', False)

        detector = FuelTheftDetector(tenant)

        if all_vehicles:
            result = detector.analyze_all_vehicles(days)
            return Response(result)

        if not vehicle_id:
            return Response({'error': 'vehicle_id required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            vehicle = FleetVehicle.objects.get(tenant=tenant, id=vehicle_id)
        except FleetVehicle.DoesNotExist:
            return Response({'error': 'Vehicle not found'}, status=status.HTTP_404_NOT_FOUND)

        anomalies = detector.analyze_vehicle(vehicle, days)

        return Response(
            {
                'vehicle_id': str(vehicle.id),
                'vehicle_reg': vehicle.registration_number,
                'period_days': days,
                'anomalies': [
                    {
                        'type': a.anomaly_type,
                        'severity': a.severity,
                        'description': a.description,
                        'evidence': a.evidence,
                        'confidence': a.confidence,
                        'detected_at': a.detected_at.isoformat(),
                    }
                    for a in anomalies
                ],
            }
        )


class OperationsCopilotView(APIView):
    """Natural language copilot for fleet operations."""

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        question = request.data.get('question', '').strip()

        if not question:
            return Response({'error': 'question required'}, status=status.HTTP_400_BAD_REQUEST)

        copilot = OperationsCopilot(tenant)
        response = copilot.ask(question)

        return Response(
            {
                'question': question,
                'answer': response.answer,
                'data': response.data,
                'query_type': response.query_type,
                'confidence': response.confidence,
                'suggested_actions': response.suggested_actions,
            }
        )


# =============================================================================
# AI DISPATCH COPILOT
# =============================================================================


class DispatchRecommendation:
    """Represents a single dispatch recommendation."""

    def __init__(
        self,
        order_id,
        driver_id,
        vehicle_id,
        score,
        reasoning,
        estimated_cost,
        estimated_eta_hours,
        compliance_flags,
        driver_hours_available,
        vehicle_range_km,
    ):
        self.order_id = order_id
        self.driver_id = driver_id
        self.vehicle_id = vehicle_id
        self.score = score  # 0-100
        self.reasoning = reasoning
        self.estimated_cost = estimated_cost
        self.estimated_eta_hours = estimated_eta_hours
        self.compliance_flags = compliance_flags
        self.driver_hours_available = driver_hours_available
        self.vehicle_range_km = vehicle_range_km


class DispatchCopilot:
    """AI Dispatch Copilot - Recommends best driver/vehicle/load combination."""

    def __init__(self, tenant, config: AIConfig = None):
        self.tenant = tenant
        self.config = config or AIConfig.from_env()
        self.llm = LLMClient(self.config)

    def recommend_dispatch(
        self, order_ids=None, vehicle_ids=None, driver_ids=None, optimize_for='COST', max_results=5
    ) -> list[DispatchRecommendation]:
        """
        Recommend best driver/vehicle combinations for orders.

        optimize_for: "COST" | "TIME" | "COMPLIANCE" | "BALANCED"
        """

        from .models import FleetVehicle, TransportOrder

        # Get available orders
        orders_qs = TransportOrder.objects.filter(tenant=self.tenant, status__in=['OPEN', 'ASSIGNED'])
        if order_ids:
            orders_qs = orders_qs.filter(id__in=order_ids)
        orders = list(orders_qs.select_related('customer').order_by('pickup_due_at')[:50])

        if not orders:
            return []

        # Get available vehicles
        vehicles_qs = FleetVehicle.objects.filter(tenant=self.tenant, status='ACTIVE')
        if vehicle_ids:
            vehicles_qs = vehicles_qs.filter(id__in=vehicle_ids)
        vehicles = list(vehicles_qs)

        # Get available drivers
        drivers_qs = FleetDriver.objects.filter(tenant=self.tenant, status='ACTIVE')
        if driver_ids:
            drivers_qs = drivers_qs.filter(id__in=driver_ids)
        drivers = list(drivers_qs)

        # Check driver availability (not on leave, hours available)
        available_drivers = []
        for d in drivers:
            hours_available = self._get_driver_available_hours(d)
            if hours_available > 0:
                available_drivers.append((d, hours_available))

        if not available_drivers:
            return []

        # Check vehicle availability (not in maintenance, not assigned to overlapping trip)
        available_vehicles = []
        for v in vehicles:
            if self._is_vehicle_available(v):
                available_vehicles.append(v)

        if not available_vehicles:
            return []

        recommendations = []

        for order in orders:
            # Score each driver-vehicle combination for this order
            combo_scores = []

            for driver, hours_available in available_drivers:
                for vehicle in available_vehicles:
                    # Check vehicle capability
                    if not self._vehicle_matches_order(vehicle, order):
                        continue

                    # Calculate score
                    score_data = self._calculate_combination_score(
                        order, driver, vehicle, hours_available, optimize_for
                    )

                    if score_data['score'] > 0:
                        combo_scores.append(
                            {
                                'driver': driver,
                                'vehicle': vehicle,
                                'score': score_data['score'],
                                'reasoning': score_data['reasoning'],
                                'estimated_cost': score_data['estimated_cost'],
                                'estimated_eta_hours': score_data['estimated_eta_hours'],
                                'compliance_flags': score_data['compliance_flags'],
                                'driver_hours_available': hours_available,
                                'vehicle_range_km': score_data['vehicle_range_km'],
                            }
                        )

            # Sort by score descending and take top results
            combo_scores.sort(key=lambda x: x['score'], reverse=True)

            for combo in combo_scores[:max_results]:
                recommendations.append(
                    DispatchRecommendation(
                        order_id=order.id,
                        driver_id=combo['driver'].id,
                        vehicle_id=combo['vehicle'].id,
                        score=combo['score'],
                        reasoning=combo['reasoning'],
                        estimated_cost=combo['estimated_cost'],
                        estimated_eta_hours=combo['estimated_eta_hours'],
                        compliance_flags=combo['compliance_flags'],
                        driver_hours_available=combo['driver_hours_available'],
                        vehicle_range_km=combo['vehicle_range_km'],
                    )
                )

        return recommendations

    def _get_driver_available_hours(self, driver) -> float:
        """Calculate driver's available driving hours based on regulations."""
        from datetime import timedelta

        from django.utils import timezone

        # Check for active leave
        from .models import DriverLeave, FleetTrip

        active_leave = DriverLeave.objects.filter(
            tenant=self.tenant,
            driver=driver,
            status=DriverLeave.Status.APPROVED,
            starts_on__lte=timezone.localdate(),
            ends_on__gte=timezone.localdate(),
        ).exists()

        if active_leave:
            return 0.0

        # Calculate hours driven in last 7 days
        week_ago = timezone.now() - timedelta(days=7)
        trips_this_week = FleetTrip.objects.filter(tenant=self.tenant, driver=driver, starts_at__gte=week_ago)
        hours_driven = sum(
            (t.ends_at - t.starts_at).total_seconds() / 3600 for t in trips_this_week if t.starts_at and t.ends_at
        )

        # Indian regulation: max 9 hours/day, 48 hours/week
        max_weekly = 48
        available = max(0, max_weekly - hours_driven)

        # Check if driver had required rest (11 hours daily, 24 hours weekly)
        last_trip = FleetTrip.objects.filter(tenant=self.tenant, driver=driver).order_by('-ends_at').first()

        if last_trip and last_trip.ends_at:
            hours_since_rest = (timezone.now() - last_trip.ends_at).total_seconds() / 3600
            if hours_since_rest < 11:  # Daily rest requirement
                available = min(available, max(0, 24 - hours_since_rest))

        return round(available, 1)

    def _is_vehicle_available(self, vehicle) -> bool:
        """Check if vehicle is available for dispatch."""
        from django.utils import timezone

        from .models import FleetMaintenanceWorkOrder, FleetTrip

        # Check maintenance work order
        active_wo = (
            FleetMaintenanceWorkOrder.objects.filter(
                tenant=self.tenant, vehicle=vehicle, status__in=['DRAFT', 'APPROVED']
            )
            .filter(Q(starts_at__lte=timezone.now(), ends_at__gte=timezone.now()) | Q(starts_at__gte=timezone.now()))
            .exists()
        )

        if active_wo:
            return False

        # Check active trip
        active_trip = FleetTrip.objects.filter(
            tenant=self.tenant, vehicle=vehicle, status__in=['IN_PROGRESS', 'LOADING', 'DISPATCHED']
        ).exists()

        return not active_trip

    def _vehicle_matches_order(self, vehicle, order) -> bool:
        """Check if vehicle meets order requirements."""
        if order.required_vehicle_type and vehicle.vehicle_type != order.required_vehicle_type:
            return False
        if order.required_vehicle_type == 'CONTAINER' and 'CONTAINER' not in (vehicle.vehicle_type or ''):
            return False
        if order.load_quantity and vehicle.capacity and vehicle.capacity < order.load_quantity:
            return False
        return True

    def _calculate_combination_score(self, order, driver, vehicle, hours_available, optimize_for) -> dict:
        """Calculate score for a driver-vehicle-order combination."""

        score = 0
        reasoning_parts = []
        compliance_flags = []

        # 1. Driver hours availability (25% weight)
        hours_score = min(hours_available / 24.0, 1.0) * 25
        score += hours_score
        reasoning_parts.append(f'Driver {driver.name} has {hours_available:.1f}h available')

        # 2. Driver performance (20% weight)
        from .models import DriverScoreCard

        latest_scorecard = (
            DriverScoreCard.objects.filter(tenant=self.tenant, driver=driver).order_by('-period_start').first()
        )

        if latest_scorecard:
            perf_score = float(latest_scorecard.overall_score) / 100.0 * 20
            score += perf_score
            reasoning_parts.append(f'Driver score: {latest_scorecard.overall_score:.0f}/100')
            if latest_scorecard.rating in ['EXCELLENT', 'GOOD']:
                reasoning_parts.append('High performance rating')
        else:
            reasoning_parts.append('No recent scorecard')

        # 3. Vehicle suitability (20% weight)
        vehicle_score = 20
        if order.required_vehicle_type and vehicle.vehicle_type == order.required_vehicle_type:
            vehicle_score = 20
            reasoning_parts.append(f'Vehicle type matches: {vehicle.vehicle_type}')
        elif order.load_quantity and vehicle.capacity:
            utilization = float(order.load_quantity) / float(vehicle.capacity)
            if utilization > 1.0:
                vehicle_score = 5
                compliance_flags.append('OVERLOADED')
            elif utilization > 0.8:
                vehicle_score = 20
                reasoning_parts.append(f'Good utilization: {utilization:.0%}')
            else:
                vehicle_score = 15
                reasoning_parts.append(f'Low utilization: {utilization:.0%}')
        score += vehicle_score

        # 4. Cost optimization (20% weight)
        estimated_cost = self._estimate_trip_cost(order, vehicle, driver)
        if optimize_for == 'COST':
            # Lower cost = higher score
            # Normalize against average cost for similar routes
            cost_score = max(0, 20 - (estimated_cost / 10000))  # Simplified
            score += min(cost_score, 20)
            reasoning_parts.append(f'Estimated cost: ₹{estimated_cost:,.0f}')
        else:
            score += 10

        # 5. Time optimization (15% weight)
        estimated_eta = self._estimate_trip_eta(order, vehicle)
        if optimize_for == 'TIME':
            time_score = max(0, 15 - (estimated_eta / 10))  # Simplified
            score += min(time_score, 15)
        else:
            score += 7
        reasoning_parts.append(f'Estimated ETA: {estimated_eta:.1f}h')

        # Compliance checks
        if hours_available < 8:
            compliance_flags.append('LOW_DRIVER_HOURS')
        if estimated_eta > 48:
            compliance_flags.append('LONG_HAUL')

        return {
            'score': round(score, 1),
            'reasoning': '; '.join(reasoning_parts),
            'estimated_cost': estimated_cost,
            'estimated_eta_hours': round(estimated_eta, 1),
            'compliance_flags': compliance_flags,
            'vehicle_range_km': self._estimate_vehicle_range(vehicle),
        }

    def _estimate_trip_cost(self, order, vehicle, driver) -> Decimal:
        """Estimate total trip cost."""
        from decimal import Decimal

        distance_km = float(order.distance_km) if hasattr(order, 'distance_km') and order.distance_km else 500

        # Fuel cost
        fuel_efficiency = float(vehicle.expected_km_per_litre) if vehicle.expected_km_per_litre else 4.0
        fuel_price = Decimal('95.00')  # ₹/litre
        fuel_cost = (Decimal(str(distance_km)) / Decimal(str(fuel_efficiency))) * fuel_price

        # Driver cost (₹/km)
        driver_cost_per_km = Decimal('25.00')
        driver_cost = Decimal(str(distance_km)) * driver_cost_per_km

        # Toll estimate
        toll_cost = Decimal(str(distance_km)) * Decimal('2.00')

        # Maintenance reserve
        maintenance = Decimal(str(distance_km)) * Decimal('3.00')

        return (fuel_cost + driver_cost + toll_cost + maintenance).quantize(Decimal('0.01'))

    def _estimate_trip_eta(self, order, vehicle) -> float:
        """Estimate trip ETA in hours."""
        distance_km = float(order.distance_km) if hasattr(order, 'distance_km') and order.distance_km else 500
        avg_speed = 50  # km/h average for trucks
        driving_hours = distance_km / avg_speed

        # Add loading/unloading time
        loading_hours = 4  # 2h loading + 2h unloading

        # Add rest breaks (1h per 4h driving)
        rest_hours = driving_hours / 4

        return driving_hours + loading_hours + rest_hours

    def _estimate_vehicle_range(self, vehicle) -> int:
        """Estimate vehicle range in km."""
        if vehicle.expected_km_per_litre and vehicle.capacity:
            # Assume 400L tank for heavy vehicles
            tank_capacity = 400
            return int(float(vehicle.expected_km_per_litre) * tank_capacity)
        return 800  # Default


class DispatchCopilotView(APIView):
    """AI Dispatch Copilot - Recommends best driver/vehicle/load combinations."""

    def post(self, request):
        tenant = getattr(request, 'tenant', None)

        order_ids = request.data.get('order_ids')
        vehicle_ids = request.data.get('vehicle_ids')
        driver_ids = request.data.get('driver_ids')
        optimize_for = request.data.get('optimize_for', 'BALANCED')
        max_results = int(request.data.get('max_results', 5))

        if optimize_for not in ['COST', 'TIME', 'COMPLIANCE', 'BALANCED']:
            return Response(
                {'error': 'optimize_for must be COST, TIME, COMPLIANCE, or BALANCED'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        copilot = DispatchCopilot(request.tenant)
        recommendations = copilot.recommend_dispatch(
            order_ids=order_ids,
            vehicle_ids=vehicle_ids,
            driver_ids=driver_ids,
            optimize_for=optimize_for,
            max_results=max_results,
        )

        return Response(
            {
                'optimize_for': optimize_for,
                'recommendations': [
                    {
                        'order_id': str(r.order_id),
                        'driver_id': str(r.driver_id),
                        'vehicle_id': str(r.vehicle_id),
                        'score': r.score,
                        'reasoning': r.reasoning,
                        'estimated_cost': str(r.estimated_cost),
                        'estimated_eta_hours': r.estimated_eta_hours,
                        'compliance_flags': r.compliance_flags,
                        'driver_hours_available': r.driver_hours_available,
                        'vehicle_range_km': r.vehicle_range_km,
                    }
                    for r in recommendations
                ],
            }
        )


# =============================================================================
# AI COLLECTIONS AGENT
# =============================================================================


class CollectionsAgent:
    """AI Collections Agent - Identifies overdue invoices, drafts follow-ups, predicts payment risk."""

    def __init__(self, tenant, config: AIConfig = None):
        self.tenant = tenant
        self.config = config or AIConfig.from_env()
        self.llm = LLMClient(self.config)

    def analyze_overdue_invoices(self, days_overdue_min=1, risk_threshold=0.7) -> list[dict]:
        """Analyze all overdue invoices and return prioritized collection actions."""
        from datetime import timedelta

        from django.db.models import Sum

        from .models import TransportCollection, TransportInvoice

        cutoff_date = timezone.localdate() - timedelta(days=days_overdue_min)

        overdue_invoices = (
            TransportInvoice.objects.filter(
                tenant=self.tenant,
                status__in=['ISSUED', 'PARTIALLY_PAID'],
                due_date__lt=cutoff_date,
            )
            .select_related('customer', 'trip', 'order')
            .order_by('due_date')
        )

        results = []

        for invoice in overdue_invoices:
            days_overdue = (timezone.localdate() - invoice.due_date).days

            # Calculate amount paid
            paid_amount = TransportCollection.objects.filter(tenant=self.tenant, invoice=invoice).aggregate(
                total=Sum('amount')
            )['total'] or Decimal('0.00')

            outstanding = invoice.amount - paid_amount
            if outstanding <= 0:
                continue

            # Get customer payment history
            customer_invoices = TransportInvoice.objects.filter(
                tenant=self.tenant, customer=invoice.customer, status__in=['ISSUED', 'PARTIALLY_PAID', 'PAID']
            ).exclude(id=invoice.id)

            payment_history = self._analyze_payment_history(customer_invoices)

            # Calculate risk score
            risk_score = self._calculate_payment_risk(days_overdue, outstanding, invoice.amount, payment_history)

            # Determine priority
            if risk_score >= 0.8:
                priority = 'CRITICAL'
            elif risk_score >= 0.6:
                priority = 'HIGH'
            elif risk_score >= 0.4:
                priority = 'MEDIUM'
            else:
                priority = 'LOW'

            # Only include if above threshold
            if risk_score < risk_threshold:
                continue

            # Generate follow-up draft
            followup_draft = self._generate_followup_draft(
                invoice, days_overdue, outstanding, priority, payment_history
            )

            # Determine suggested channel
            channel = self._determine_best_channel(invoice.customer, days_overdue, priority)

            results.append(
                {
                    'invoice_id': str(invoice.id),
                    'invoice_number': invoice.invoice_number,
                    'customer_id': str(invoice.customer_id),
                    'customer_name': invoice.customer.name,
                    'customer_phone': invoice.customer.phone,
                    'customer_email': invoice.customer.email,
                    'invoice_date': str(invoice.invoice_date),
                    'due_date': str(invoice.due_date),
                    'days_overdue': days_overdue,
                    'invoice_amount': str(invoice.amount),
                    'paid_amount': str(paid_amount),
                    'outstanding': str(outstanding),
                    'priority': priority,
                    'risk_score': round(risk_score, 2),
                    'payment_history': payment_history,
                    'followup_draft': followup_draft,
                    'suggested_channel': channel,
                    'suggested_actions': self._suggest_collection_actions(priority, days_overdue, payment_history),
                }
            )

        # Sort by priority and days overdue
        priority_order = {'CRITICAL': 0, 'HIGH': 1, 'MEDIUM': 2, 'LOW': 3}
        results.sort(key=lambda x: (priority_order.get(x['priority'], 4), -x['days_overdue']))

        return results

    def _analyze_payment_history(self, invoices) -> dict:
        """Analyze customer's payment behavior."""

        if not invoices.exists():
            return {
                'total_invoices': 0,
                'paid_on_time': 0,
                'paid_late': 0,
                'avg_days_late': 0,
                'default_rate': 0,
            }

        total = invoices.count()
        paid_on_time = 0
        paid_late = 0
        total_days_late = 0

        for inv in invoices:
            if inv.status == 'PAID':
                collections = TransportCollection.objects.filter(tenant=self.tenant, invoice=inv).order_by(
                    'received_date'
                )

                if collections.exists():
                    last_collection = collections.last()
                    days_diff = (last_collection.received_date - inv.due_date).days
                    if days_diff <= 0:
                        paid_on_time += 1
                    else:
                        paid_late += 1
                        total_days_late += days_diff

        avg_days_late = total_days_late / paid_late if paid_late > 0 else 0
        default_rate = (total - paid_on_time - paid_late) / total if total > 0 else 0

        return {
            'total_invoices': total,
            'paid_on_time': paid_on_time,
            'paid_late': paid_late,
            'avg_days_late': round(avg_days_late, 1),
            'default_rate': round(default_rate, 2),
        }

    def _calculate_payment_risk(self, days_overdue, outstanding, invoice_amount, payment_history) -> float:
        """Calculate payment risk score (0-1)."""
        risk = 0.0

        # Days overdue factor (0-0.4)
        if days_overdue > 90:
            risk += 0.4
        elif days_overdue > 60:
            risk += 0.3
        elif days_overdue > 30:
            risk += 0.2
        elif days_overdue > 15:
            risk += 0.15
        elif days_overdue > 7:
            risk += 0.1
        elif days_overdue > 0:
            risk += 0.05

        # Outstanding ratio factor (0-0.3)
        if invoice_amount > 0:
            ratio = float(outstanding) / float(invoice_amount)
            risk += min(ratio * 0.3, 0.3)

        # Payment history factor (0-0.3)
        if payment_history['total_invoices'] > 0:
            late_rate = payment_history['paid_late'] / max(payment_history['total_invoices'], 1)
            default_rate = payment_history['default_rate']
            risk += (late_rate * 0.2) + (default_rate * 0.1)
        else:
            risk += 0.15  # Unknown history = moderate risk

        return min(risk, 1.0)

    def _generate_followup_draft(self, invoice, days_overdue, outstanding, priority, payment_history) -> dict:
        """Generate follow-up message draft using LLM."""
        system_prompt = f"""You are an expert collections specialist. Draft a professional but firm payment follow-up message.
Customer: {invoice.customer.name}
Invoice: {invoice.invoice_number} (₹{outstanding:,.2f} outstanding)
Days overdue: {days_overdue}
Priority: {priority}
Customer payment history: {payment_history}

Guidelines:
- Professional, respectful but firm tone
- Reference specific invoice and amount
- Include clear call to action
- Escalate urgency based on priority
- Offer payment options if appropriate
- Keep under 160 chars for SMS, 500 for WhatsApp/Email
"""

        prompt = f'Draft a {priority.lower()} priority collection message for invoice {invoice.invoice_number} (₹{outstanding:,.2f}, {days_overdue} days overdue).'

        try:
            content = self.llm.complete(prompt, system_prompt, max_tokens=300, temperature=0.3)
        except Exception:
            content = self._fallback_draft(invoice, days_overdue, outstanding, priority)

        return {
            'subject': f'Payment Reminder: Invoice {invoice.invoice_number} - ₹{outstanding:,.2f} Overdue',
            'message': content,
            'channel': 'whatsapp' if priority in ['CRITICAL', 'HIGH'] else 'email',
        }

    def _fallback_draft(self, invoice, days_overdue, outstanding, priority) -> str:
        """Fallback draft if LLM fails."""
        templates = {
            'CRITICAL': f'URGENT: Invoice {invoice.invoice_number} (₹{outstanding:,.2f}) is {days_overdue} days overdue. Immediate payment required to avoid legal action. Contact us immediately.',
            'HIGH': f'Payment Overdue: Invoice {invoice.invoice_number} for ₹{outstanding:,.2f} was due {days_overdue} days ago. Please process payment today to avoid escalation.',
            'MEDIUM': f'Reminder: Invoice {invoice.invoice_number} (₹{outstanding:,.2f}) is {days_overdue} days past due. Kindly arrange payment at your earliest convenience.',
            'LOW': f'Gentle reminder: Invoice {invoice.invoice_number} (₹{outstanding:,.2f}) is overdue by {days_overdue} days. We appreciate your prompt attention.',
        }
        return templates.get(priority, templates['MEDIUM'])

    def _determine_best_channel(self, customer, days_overdue, priority) -> str:
        """Determine best communication channel."""
        if priority in ['CRITICAL', 'HIGH']:
            if customer.phone:
                return 'whatsapp'
            elif customer.email:
                return 'email'
        return 'email' if customer.email else 'sms'

    def _suggest_collection_actions(self, priority, days_overdue, payment_history) -> list:
        """Suggest collection actions based on priority."""
        actions = []

        if priority == 'CRITICAL':
            actions = [
                'Send immediate WhatsApp + SMS + Email',
                'Call customer directly',
                'Escalate to legal/collections agency',
                'Consider stopping credit supply',
                'File legal notice if >90 days overdue',
            ]
        elif priority == 'HIGH':
            actions = [
                'Send WhatsApp + Email reminder',
                'Call customer within 24 hours',
                'Send formal demand letter',
                'Review credit terms',
            ]
        elif priority == 'MEDIUM':
            actions = [
                'Send WhatsApp/Email reminder',
                'Follow up in 3 days if no response',
                'Offer payment plan if needed',
            ]
        else:
            actions = [
                'Send polite email reminder',
                'Follow up in 7 days',
            ]

        return actions


class CollectionsAgentView(APIView):
    """AI Collections Agent API - Analyzes overdue invoices and generates collection actions."""

    def post(self, request):
        tenant = getattr(request, 'tenant', None)

        days_overdue_min = int(request.data.get('days_overdue_min', 1))
        risk_threshold = float(request.data.get('risk_threshold', 0.3))
        customer_id = request.data.get('customer_id')

        agent = CollectionsAgent(request.tenant)
        results = agent.analyze_overdue_invoices(days_overdue_min, risk_threshold)

        if customer_id:
            results = [r for r in results if r['customer_id'] == customer_id]

        # Summary stats
        total_outstanding = sum(Decimal(r['outstanding']) for r in results)
        critical_count = sum(1 for r in results if r['priority'] == 'CRITICAL')
        high_count = sum(1 for r in results if r['priority'] == 'HIGH')

        return Response(
            {
                'summary': {
                    'total_overdue_invoices': len(results),
                    'total_outstanding': str(total_outstanding),
                    'critical_priority': critical_count,
                    'high_priority': high_count,
                    'medium_priority': sum(1 for r in results if r['priority'] == 'MEDIUM'),
                    'low_priority': sum(1 for r in results if r['priority'] == 'LOW'),
                },
                'invoices': results,
            }
        )


# =============================================================================
# AI DOCUMENT EXTRACTOR
# =============================================================================


class DocumentExtractionResult:
    """Result of document extraction."""

    def __init__(self, document_id, doc_type, extracted_fields, confidence, needs_review, raw_text, processing_time_ms):
        self.document_id = document_id
        self.doc_type = doc_type
        self.extracted_fields = extracted_fields
        self.confidence = confidence
        self.needs_review = needs_review
        self.raw_text = raw_text
        self.processing_time_ms = processing_time_ms


class DocumentExtractor:
    """AI Document Extractor - Extracts structured data from logistics documents."""

    SUPPORTED_TYPES = {
        'LORRY_RECEIPT': 'Lorry Receipt (LR/Bilty)',
        'INVOICE': 'Supplier/Customer Invoice',
        'EWAY_BILL': 'E-Way Bill',
        'RC': 'Registration Certificate (RC)',
        'INSURANCE': 'Insurance Policy',
        'PERMIT': 'Vehicle Permit',
        'PUC': 'Pollution Under Control Certificate',
        'FITNESS': 'Fitness Certificate',
        'DRIVING_LICENSE': 'Driving License',
        'PAN_CARD': 'PAN Card',
        'GST_CERT': 'GST Registration Certificate',
        'OTHER': 'Other Document',
    }

    # Expected fields for each document type
    EXPECTED_FIELDS = {
        'LORRY_RECEIPT': [
            'lr_number',
            'lr_date',
            'consignor_name',
            'consignor_gstin',
            'consignor_address',
            'consignee_name',
            'consignee_gstin',
            'consignee_address',
            'vehicle_number',
            'driver_name',
            'driver_license',
            'goods_description',
            'package_count',
            'weight_kg',
            'freight_amount',
            'payment_type',
            'eway_bill_number',
            'loading_point',
            'unloading_point',
        ],
        'INVOICE': [
            'invoice_number',
            'invoice_date',
            'seller_name',
            'seller_gstin',
            'seller_address',
            'buyer_name',
            'buyer_gstin',
            'buyer_address',
            'item_description',
            'item_quantity',
            'item_unit',
            'item_rate',
            'item_amount',
            'item_gst_rate',
            'item_gst_amount',
            'subtotal',
            'total_gst',
            'total_amount',
            'payment_terms',
            'due_date',
            'irn',
            'ack_number',
            'ack_date',
        ],
        'EWAY_BILL': [
            'eway_bill_number',
            'eway_bill_date',
            'validity_start',
            'validity_end',
            'generator_gstin',
            'generator_name',
            'from_state',
            'from_place',
            'to_state',
            'to_place',
            'distance_km',
            'vehicle_number',
            'transporter_id',
            'transporter_name',
            'goods_description',
            'hsn_code',
            'quantity',
            'value',
            'taxable_value',
            'cgst',
            'sgst',
            'igst',
            'cess',
        ],
        'RC': [
            'registration_number',
            'chassis_number',
            'engine_number',
            'owner_name',
            'owner_address',
            'owner_father_name',
            'vehicle_class',
            'vehicle_type',
            'fuel_type',
            'manufacturing_year',
            'registration_date',
            'validity_date',
            'rto_code',
            'rto_name',
            'color',
            'seating_capacity',
            'standing_capacity',
            'unladen_weight',
            'gross_weight',
            'insurance_number',
            'insurance_expiry',
            'permit_number',
            'permit_expiry',
            'fitness_expiry',
            'puc_expiry',
        ],
        'INSURANCE': [
            'policy_number',
            'policy_type',
            'insurer_name',
            'insurer_branch',
            'insured_name',
            'insured_address',
            'vehicle_number',
            'sum_insured',
            'premium_amount',
            'start_date',
            'end_date',
            'policy_document_number',
            'addon_covers',
            'ncb_percentage',
            'idv',
            'deductible',
            'claim_history',
        ],
        'PERMIT': [
            'permit_number',
            'permit_type',
            'vehicle_number',
            'owner_name',
            'owner_address',
            'permit_issuing_authority',
            'valid_from',
            'valid_to',
            'route_details',
            'permit_conditions',
            'fee_paid',
            'permit_category',
        ],
        'PUC': [
            'certificate_number',
            'vehicle_number',
            'test_date',
            'expiry_date',
            'testing_station_name',
            'testing_station_code',
            'emission_norms',
            'co_percentage',
            'hc_ppm',
            'smoke_density',
            'result',
        ],
        'FITNESS': [
            'certificate_number',
            'vehicle_number',
            'test_date',
            'expiry_date',
            'testing_station_name',
            'testing_station_code',
            'result',
            'conditions',
            'next_due_date',
        ],
        'DRIVING_LICENSE': [
            'license_number',
            'holder_name',
            'father_name',
            'dob',
            'blood_group',
            'address',
            'issue_date',
            'expiry_date',
            'issuing_rto',
            'vehicle_classes',
            'badge_number',
            'badge_expiry',
        ],
        'PAN_CARD': ['pan_number', 'holder_name', 'father_name', 'dob', 'issue_date'],
        'GST_CERT': [
            'gstin',
            'legal_name',
            'trade_name',
            'constitution',
            'address',
            'state',
            'registration_date',
            'valid_from',
            'valid_to',
            'status',
            'nature_of_business',
        ],
    }

    def __init__(self, tenant, config: AIConfig = None):
        self.tenant = tenant
        self.config = config or AIConfig.from_env()
        self.llm = LLMClient(self.config)

    def extract(self, document_id, doc_type, file_content, mime_type) -> DocumentExtractionResult:
        """Extract structured data from document."""
        import time

        start_time = time.time()

        if doc_type not in self.SUPPORTED_TYPES:
            doc_type = 'OTHER'

        # Extract text from file based on mime type
        raw_text = self._extract_text(file_content, mime_type)

        if not raw_text or len(raw_text.strip()) < 10:
            return DocumentExtractionResult(
                document_id=document_id,
                doc_type=doc_type,
                extracted_fields={},
                confidence=0.0,
                needs_review=True,
                raw_text=raw_text,
                processing_time_ms=int((time.time() - start_time) * 1000),
            )

        # Extract fields using LLM
        extracted_fields, confidence = self._extract_fields_with_llm(raw_text, doc_type)

        # Determine if review needed
        needs_review = confidence < 0.7 or self._has_missing_critical_fields(extracted_fields, doc_type)

        processing_time = int((time.time() - start_time) * 1000)

        return DocumentExtractionResult(
            document_id=document_id,
            doc_type=doc_type,
            extracted_fields=extracted_fields,
            confidence=confidence,
            needs_review=needs_review,
            raw_text=raw_text,
            processing_time_ms=processing_time,
        )

    def _extract_text(self, file_content, mime_type) -> str:
        """Extract text from various file types."""
        # This is a simplified version - in production, use proper libraries
        # pdfplumber, python-docx, PIL/pytesseract for images
        try:
            if mime_type == 'application/pdf':
                # Would use pdfplumber or PyMuPDF
                return '[PDF content - would extract with pdfplumber]'
            elif mime_type in ['image/jpeg', 'image/png', 'image/tiff']:
                # Would use pytesseract OCR
                return '[Image content - would extract with OCR]'
            elif mime_type in [
                'application/msword',
                'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            ]:
                # Would use python-docx
                return '[DOCX content - would extract with python-docx]'
            else:
                return file_content.decode('utf-8', errors='ignore')
        except Exception:
            return ''

    def _extract_fields_with_llm(self, text: str, doc_type: str) -> tuple[dict, float]:
        """Extract structured fields using LLM."""
        expected = self.EXPECTED_FIELDS.get(doc_type, [])

        system_prompt = f"""You are an expert document extraction system for Indian logistics documents.
Extract the following fields from the document text:
{json.dumps(expected, indent=2)}

Rules:
1. Return ONLY valid JSON with extracted fields
2. For missing fields, use null
3. For dates, use YYYY-MM-DD format
4. For amounts, use numeric values
5. Include confidence score (0-1) for each field
6. Overall confidence should reflect extraction quality

Document type: {doc_type} - {self.SUPPORTED_TYPES.get(doc_type, 'Unknown')}
"""

        prompt = f'Document text:\n{text[:8000]}'

        try:
            result = self.llm.complete(prompt, system_prompt, max_tokens=2000, temperature=0.1)

            # Parse JSON from response
            import re

            json_match = re.search(r'\{.*\}', result, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())

                # Calculate overall confidence
                confidences = []
                cleaned = {}
                for key, value in data.items():
                    if isinstance(value, dict) and 'value' in value and 'confidence' in value:
                        cleaned[key] = value['value']
                        confidences.append(value['confidence'])
                    else:
                        cleaned[key] = value
                        confidences.append(0.8)  # Default confidence

                overall_confidence = sum(confidences) / len(confidences) if confidences else 0.5
                return cleaned, min(overall_confidence, 1.0)
        except Exception:
            pass

        return {}, 0.3

    def _has_missing_critical_fields(self, fields: dict, doc_type: str) -> bool:
        """Check if critical fields are missing."""
        critical_fields = {
            'LORRY_RECEIPT': ['lr_number', 'consignor_name', 'consignee_name', 'vehicle_number'],
            'INVOICE': ['invoice_number', 'seller_name', 'buyer_name', 'total_amount'],
            'EWAY_BILL': ['eway_bill_number', 'goods_description', 'vehicle_number'],
            'RC': ['registration_number', 'chassis_number', 'engine_number', 'owner_name'],
            'INSURANCE': ['policy_number', 'insurer_name', 'vehicle_number', 'sum_insured'],
            'PERMIT': ['permit_number', 'vehicle_number', 'owner_name'],
        }

        critical = critical_fields.get(doc_type, [])
        for field in critical:
            if not fields.get(field):
                return True
        return False

    def batch_extract(self, documents: list) -> list[DocumentExtractionResult]:
        """Extract from multiple documents."""
        results = []
        for doc in documents:
            result = self.extract(
                document_id=doc['document_id'],
                doc_type=doc['doc_type'],
                file_content=doc['file_content'],
                mime_type=doc['mime_type'],
            )
            results.append(result)
        return results


class DocumentExtractorView(APIView):
    """AI Document Extractor API - Extract structured data from logistics documents."""

    def post(self, request):
        tenant = getattr(request, 'tenant', None)

        documents = request.data.get('documents', [])
        if not documents:
            return Response({'error': 'documents array required'}, status=status.HTTP_400_BAD_REQUEST)

        extractor = DocumentExtractor(request.tenant)
        results = extractor.batch_extract(documents)

        return Response(
            {
                'results': [
                    {
                        'document_id': r.document_id,
                        'doc_type': r.doc_type,
                        'doc_type_label': extractor.SUPPORTED_TYPES.get(r.doc_type, r.doc_type),
                        'extracted_fields': r.extracted_fields,
                        'confidence': round(r.confidence, 2),
                        'needs_review': r.needs_review,
                        'processing_time_ms': r.processing_time_ms,
                    }
                    for r in results
                ],
                'summary': {
                    'total': len(results),
                    'needs_review': sum(1 for r in results if r.needs_review),
                    'high_confidence': sum(1 for r in results if r.confidence >= 0.8),
                    'avg_confidence': round(sum(r.confidence for r in results) / len(results), 2) if results else 0,
                },
            }
        )


# =============================================================================
# AI EXCEPTION RESOLVER
# =============================================================================


class ExceptionResolution:
    """Represents a resolved exception with root cause analysis."""

    def __init__(
        self,
        exception_id,
        exception_type,
        root_cause,
        confidence,
        explanation,
        suggested_actions,
        evidence,
        related_entities,
    ):
        self.exception_id = exception_id
        self.exception_type = exception_type
        self.root_cause = root_cause
        self.confidence = confidence
        self.explanation = explanation
        self.suggested_actions = suggested_actions
        self.evidence = evidence
        self.related_entities = related_entities


class ExceptionResolver:
    """AI Exception Resolver - Analyzes and explains fleet/finance exceptions."""

    EXCEPTION_TYPES = {
        'FUEL_VARIANCE': 'Fuel consumption variance from expected',
        'ROUTE_DEVIATION': 'Vehicle deviated from planned route',
        'INVOICE_MISMATCH': "Invoice data doesn't match order/LR",
        'DETENTION': 'Loading/unloading exceeded free time',
        'DELAYED_POD': 'Proof of delivery submitted late',
        'MAINTENANCE_OVERDUE': 'Vehicle maintenance overdue',
        'DRIVER_HOURS_VIOLATION': 'Driver exceeded allowed hours',
        'WEIGHT_DISCREPANCY': 'Actual weight differs from declared',
        'TEMPERATURE_EXCURSION': 'Cold chain temperature out of range',
        'TOLL_MISMATCH': "Toll charges don't match route",
    }

    def __init__(self, tenant, config: AIConfig = None):
        self.tenant = tenant
        self.config = config or AIConfig.from_env()
        self.llm = LLMClient(self.config)

    def resolve_exception(self, exception_data: dict) -> ExceptionResolution:
        """Resolve an exception by analyzing root causes."""
        exception_type = exception_data.get('exception_type')
        exception_id = exception_data.get('exception_id')

        if exception_type not in self.EXCEPTION_TYPES:
            raise ValueError(f'Unknown exception type: {exception_type}')

        # Route to specific resolver
        resolver_method = getattr(self, f'_resolve_{exception_type.lower()}', self._resolve_generic)
        return resolver_method(exception_data)

    def _resolve_fuel_variance(self, data: dict) -> ExceptionResolution:
        """Resolve fuel consumption variance."""
        vehicle_id = data.get('vehicle_id')
        trip_id = data.get('trip_id')
        expected_kmpl = Decimal(str(data.get('expected_kmpl', 0)))
        actual_kmpl = Decimal(str(data.get('actual_kmpl', 0)))
        variance_pct = float((expected_kmpl - actual_kmpl) / expected_kmpl * 100) if expected_kmpl else 0

        # Analyze potential causes
        causes = []
        evidence = []

        if variance_pct > 15:
            causes.append('Possible fuel theft or pilferage')
            evidence.append(f'Variance {variance_pct:.1f}% exceeds 15% threshold')
        elif variance_pct > 10:
            causes.append('Possible fuel leakage or inefficient driving')
            evidence.append(f'Variance {variance_pct:.1f}% exceeds 10% threshold')
        elif variance_pct > 5:
            causes.append('Normal variance or minor inefficiency')
            evidence.append(f'Variance {variance_pct:.1f}% within normal range')
        else:
            causes.append('Within acceptable variance')
            evidence.append(f'Variance {variance_pct:.1f}% is normal')

        # Check for fuel theft patterns
        from .models import FleetVehicle, TripExpenseLine

        vehicle = None
        if vehicle_id:
            try:
                vehicle = FleetVehicle.objects.get(id=vehicle_id, tenant=self.tenant)
            except:
                pass

        if vehicle:
            recent_fuel = TripExpenseLine.objects.filter(
                tenant=self.tenant, vehicle=vehicle, category='FUEL', status__in=['APPROVED', 'SUBMITTED']
            ).order_by('-incurred_at')[:10]

            if recent_fuel.count() >= 3:
                kmpl_values = []
                for exp in recent_fuel:
                    if exp.quantity_litres and exp.odometer_km:
                        # Would need previous odometer to calculate
                        pass

        # Generate explanation
        explanation = f'Fuel variance of {variance_pct:.1f}% detected. '
        if variance_pct > 10:
            explanation += 'This exceeds normal variance thresholds. Primary suspects: '
            explanation += ', '.join(causes[:-1]) if len(causes) > 1 else causes[0]
        else:
            explanation += 'Variance is within acceptable limits. '
            explanation += causes[0]

        # Suggested actions
        actions = []
        if variance_pct > 15:
            actions = [
                'Immediate fuel tank inspection',
                'Review fuel card transactions for anomalies',
                'Check for fuel card cloning/skimming',
                'Audit fuel receipts vs GPS locations',
                'Install fuel level sensors if not present',
            ]
        elif variance_pct > 10:
            actions = [
                'Review driver fueling patterns',
                'Check for fuel leakage',
                'Audit recent fuel purchases',
                'Verify fuel card usage',
            ]
        else:
            actions = ['Monitor trend', 'No immediate action needed']

        confidence = min(0.9, 0.5 + min(abs(variance_pct) / 20, 0.4))

        return ExceptionResolution(
            exception_id=data.get('exception_id'),
            exception_type='FUEL_VARIANCE',
            root_cause='; '.join(causes[:2]),
            confidence=confidence,
            explanation=explanation,
            suggested_actions=actions,
            evidence=evidence,
            related_entities={'vehicle_id': vehicle_id, 'trip_id': trip_id} if vehicle_id or trip_id else {},
        )

    def _resolve_route_deviation(self, data: dict) -> ExceptionResolution:
        """Resolve route deviation exception."""
        trip_id = data.get('trip_id')
        deviation_km = Decimal(str(data.get('deviation_km', 0)))
        deviation_pct = float(data.get('deviation_pct', 0))
        reason = data.get('reason', '')

        causes = []
        evidence = []

        if deviation_pct > 20:
            causes.append('Significant unauthorized route change')
            evidence.append(f'Deviation {deviation_pct:.1f}% exceeds 20% threshold')
        elif deviation_pct > 10:
            causes.append('Moderate route deviation - possible traffic avoidance')
            evidence.append(f'Deviation {deviation_pct:.1f}% exceeds 10% threshold')
        elif deviation_pct > 5:
            causes.append('Minor route optimization or traffic diversion')
            evidence.append(f'Deviation {deviation_pct:.1f}% within acceptable range')
        else:
            causes.append('Minor GPS variance or mapping difference')
            evidence.append(f'Deviation {deviation_pct:.1f}% is normal')

        if reason:
            causes.append(f'Driver reported: {reason}')

        # Check for geofence violations
        from .models import FleetTripLocation

        if trip_id:
            geofence_violations = FleetTripLocation.objects.filter(
                tenant=self.tenant, trip_id=trip_id, is_geofence_violation=True
            ).count()
            if geofence_violations > 0:
                causes.append(f'{geofence_violations} geofence violations detected')
                evidence.append(f'{geofence_violations} geofence alerts during trip')

        explanation = f'Route deviation of {deviation_pct:.1f}% ({deviation_km:.1f} km). '
        if deviation_pct > 10:
            explanation += 'Significant deviation requiring investigation. '
        explanation += '; '.join(causes[:2])

        actions = []
        if deviation_pct > 20:
            actions = [
                'Contact driver immediately for explanation',
                'Review GPS trace for unauthorized stops',
                'Check for cargo theft or diversion',
                'Verify customer delivery location',
            ]
        elif deviation_pct > 10:
            actions = [
                'Request driver explanation',
                'Review route vs traffic conditions',
                'Update route planning if recurring',
            ]
        else:
            actions = ['Log for trend analysis', 'No immediate action needed']

        confidence = min(0.9, 0.5 + min(deviation_pct / 30, 0.4))

        return ExceptionResolution(
            exception_id=data.get('exception_id'),
            exception_type='ROUTE_DEVIATION',
            root_cause='; '.join(causes[:2]),
            confidence=confidence,
            explanation=explanation,
            suggested_actions=actions,
            evidence=evidence,
            related_entities={'trip_id': trip_id} if trip_id else {},
        )

    def _resolve_invoice_mismatch(self, data: dict) -> ExceptionResolution:
        """Resolve invoice mismatch exception."""
        invoice_id = data.get('invoice_id')
        mismatch_fields = data.get('mismatch_fields', [])
        source = data.get('source', '')  # "LR", "PO", "GRN", "E-Way Bill"

        causes = []
        evidence = []

        for field in mismatch_fields:
            if 'amount' in field.lower() or 'rate' in field.lower():
                causes.append(f'Amount/rate mismatch in {field}')
                evidence.append(f'Financial discrepancy in {field}')
            elif 'quantity' in field.lower() or 'qty' in field.lower():
                causes.append(f'Quantity mismatch in {field}')
                evidence.append(f'Quantity variance in {field}')
            elif 'gst' in field.lower() or 'tax' in field.lower():
                causes.append(f'Tax/GST mismatch in {field}')
                evidence.append('Tax calculation discrepancy')
            else:
                causes.append(f'Data mismatch in {field}')
                evidence.append(f'Field mismatch: {field}')

        explanation = f'Invoice mismatch detected against {source or "source document"}. '
        explanation += f'Fields with discrepancies: {", ".join(mismatch_fields)}. '
        explanation += 'Primary causes: ' + '; '.join(causes[:2])

        actions = [
            'Compare invoice line-by-line with source document',
            'Contact vendor for clarification',
            'Check for data entry errors',
            'Verify GST calculations',
            'Update master data if systematic',
        ]

        if len(mismatch_fields) > 3:
            actions.insert(0, 'Escalate to finance team for detailed reconciliation')

        confidence = min(0.9, 0.6 + len(mismatch_fields) * 0.05)

        return ExceptionResolution(
            exception_id=data.get('exception_id'),
            exception_type='INVOICE_MISMATCH',
            root_cause='; '.join(causes[:2]),
            confidence=confidence,
            explanation=explanation,
            suggested_actions=actions,
            evidence=evidence,
            related_entities={'invoice_id': invoice_id} if invoice_id else {},
        )

    def _resolve_detention(self, data: dict) -> ExceptionResolution:
        """Resolve detention exception."""
        appointment_id = data.get('appointment_id')
        detention_hours = Decimal(str(data.get('detention_hours', 0)))
        free_hours = Decimal(str(data.get('free_hours', 2)))

        causes = []
        evidence = []

        if detention_hours > free_hours * 3:
            causes.append('Severe detention - operational failure')
            evidence.append(f'Detention {detention_hours:.1f}h vs {free_hours:.1f}h free time')
        elif detention_hours > free_hours:
            causes.append('Moderate detention - process inefficiency')
            evidence.append(f'Exceeded free time by {(detention_hours - free_hours):.1f}h')
        else:
            causes.append('Minor delay within buffer')
            evidence.append('Within free time buffer')

        # Check for recurring detention at same site
        from .models import DockAppointment

        if appointment_id:
            try:
                appointment = DockAppointment.objects.get(id=appointment_id)
                site_detentions = DockAppointment.objects.filter(
                    tenant=self.tenant, dock=appointment.dock, detention_revenue__isnull=False
                ).count()
                if site_detentions > 5:
                    causes.append(f'Recurring detention at this site ({site_detentions} instances)')
                    evidence.append('Site has history of detention issues')
            except:
                pass

        explanation = f'Detention of {detention_hours:.1f}h detected (free time: {free_hours:.1f}h). '
        explanation += '; '.join(causes[:2])

        actions = []
        if detention_hours > free_hours * 2:
            actions = [
                'Generate debit note for customer',
                'Review dock scheduling process',
                'Negotiate better free time terms',
                'Escalate to customer management',
            ]
        elif detention_hours > free_hours:
            actions = [
                'Generate detention claim',
                'Review dock scheduling',
                'Contact customer for faster turnaround',
            ]
        else:
            actions = ['Monitor for trends', 'No immediate action']

        confidence = min(0.9, 0.5 + min(float(detention_hours) / 20, 0.4))

        return ExceptionResolution(
            exception_id=data.get('exception_id'),
            exception_type='DETENTION',
            root_cause='; '.join(causes[:2]),
            confidence=confidence,
            explanation=explanation,
            suggested_actions=actions,
            evidence=evidence,
            related_entities={'appointment_id': appointment_id} if appointment_id else {},
        )

    def _resolve_delayed_pod(self, data: dict) -> ExceptionResolution:
        """Resolve delayed POD exception."""
        trip_id = data.get('trip_id')
        delay_hours = Decimal(str(data.get('delay_hours', 0)))

        causes = []
        evidence = []

        if delay_hours > 48:
            causes.append('Critical POD delay - revenue recognition blocked')
            evidence.append(f'POD delayed by {delay_hours:.1f}h (>48h)')
        elif delay_hours > 24:
            causes.append('Significant POD delay - invoicing delayed')
            evidence.append(f'POD delayed by {delay_hours:.1f}h (>24h)')
        elif delay_hours > 4:
            causes.append('Moderate POD delay - process gap')
            evidence.append(f'POD delayed by {delay_hours:.1f}h (>4h)')
        else:
            causes.append('Minor POD delay - normal processing')
            evidence.append(f'POD delayed by {delay_hours:.1f}h')

        # Check for driver connectivity issues
        from .models import FleetTrip

        if trip_id:
            try:
                trip = FleetTrip.objects.get(id=trip_id)
                if trip.driver and trip.driver.user:
                    # Check driver app activity
                    pass
            except:
                pass

        explanation = f'POD submission delayed by {delay_hours:.1f}h. '
        explanation += '; '.join(causes[:2])

        actions = []
        if delay_hours > 24:
            actions = [
                'Contact driver immediately for POD submission',
                'Escalate to operations manager',
                'Use alternative POD collection method',
                'Manually create POD if driver unavailable',
            ]
        elif delay_hours > 4:
            actions = [
                'Send reminder to driver via app/WhatsApp',
                'Provide POD upload link',
                'Follow up in 2 hours',
            ]
        else:
            actions = ['Send gentle reminder', 'Monitor for submission']

        confidence = min(0.9, 0.5 + min(float(delay_hours) / 50, 0.4))

        return ExceptionResolution(
            exception_id=data.get('exception_id'),
            exception_type='DELAYED_POD',
            root_cause='; '.join(causes[:2]),
            confidence=confidence,
            explanation=explanation,
            suggested_actions=actions,
            evidence=evidence,
            related_entities={'trip_id': trip_id} if trip_id else {},
        )

    def _resolve_generic(self, data: dict) -> ExceptionResolution:
        """Generic exception resolver using LLM."""
        exception_type = data.get('exception_type', 'UNKNOWN')

        system_prompt = f"""You are an expert fleet operations analyst. Analyze this exception and provide:
1. Root cause analysis
2. Evidence summary
3. Recommended actions
4. Confidence score (0-1)

Exception type: {self.EXCEPTION_TYPES.get(exception_type, 'Unknown')}
Exception data: {json.dumps(data, default=str)}

Return JSON with: root_cause, explanation, suggested_actions (list), evidence (list), confidence (0-1)"""

        prompt = f'Analyze this {exception_type} exception: {json.dumps(data, default=str)}'

        try:
            result = self.llm.complete(prompt, system_prompt, max_tokens=800, temperature=0.2)
            import re

            json_match = re.search(r'\{.*\}', result, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
                return ExceptionResolution(
                    exception_id=data.get('exception_id'),
                    exception_type=exception_type,
                    root_cause=parsed.get('root_cause', 'Unknown'),
                    confidence=parsed.get('confidence', 0.5),
                    explanation=parsed.get('explanation', 'Analysis completed'),
                    suggested_actions=parsed.get('suggested_actions', []),
                    evidence=parsed.get('evidence', []),
                    related_entities={},
                )
        except Exception:
            pass

        return ExceptionResolution(
            exception_id=data.get('exception_id'),
            exception_type=exception_type,
            root_cause='Unable to determine automatically',
            confidence=0.3,
            explanation=f'Exception of type {exception_type} requires manual investigation',
            suggested_actions=['Manual review required', 'Gather more data'],
            evidence=['Insufficient data for automated analysis'],
            related_entities={},
        )


class ExceptionResolverView(APIView):
    """AI Exception Resolver API - Analyzes and explains fleet/finance exceptions."""

    def post(self, request):
        tenant = getattr(request, 'tenant', None)
        exception_data = request.data.get('exception', {})

        if not exception_data:
            return Response({'error': 'exception data required'}, status=status.HTTP_400_BAD_REQUEST)

        resolver = ExceptionResolver(request.tenant)
        resolution = resolver.resolve_exception(exception_data)

        return Response(
            {
                'exception_id': str(resolution.exception_id) if resolution.exception_id else None,
                'exception_type': resolution.exception_type,
                'root_cause': resolution.root_cause,
                'explanation': resolution.explanation,
                'confidence': round(resolution.confidence, 2),
                'suggested_actions': resolution.suggested_actions,
                'evidence': resolution.evidence,
                'related_entities': {k: str(v) for k, v in resolution.related_entities.items()},
            }
        )


# =============================================================================
# AI MAINTENANCE ADVISOR
# =============================================================================


class MaintenanceAdvisor:
    """AI Maintenance Advisor - Ranks vehicles by failure risk and recommends service actions."""

    def __init__(self, tenant, config: AIConfig = None):
        self.tenant = tenant
        self.config = config or AIConfig.from_env()
        self.llm = LLMClient(self.config)

    def analyze_fleet_health(self, vehicle_ids=None) -> list[dict]:
        """Analyze all vehicles and return ranked maintenance recommendations."""
        from datetime import timedelta

        from .models import FleetMaintenanceRecord, FleetMaintenanceWorkOrder, FleetVehicle

        vehicles_qs = FleetVehicle.objects.filter(tenant=self.tenant, status='ACTIVE')
        if vehicle_ids:
            vehicles_qs = vehicles_qs.filter(id__in=vehicle_ids)

        vehicles = list(vehicles_qs)
        recommendations = []

        for vehicle in vehicles:
            risk_score = 0
            risk_factors = []
            recommended_actions = []

            # 1. Check overdue maintenance
            overdue_records = FleetMaintenanceRecord.objects.filter(
                tenant=self.tenant, vehicle=vehicle, next_due_date__lt=timezone.localdate()
            ).order_by('next_due_date')

            overdue_count = overdue_records.count()
            if overdue_count > 0:
                risk_score += min(overdue_count * 15, 40)
                risk_factors.append(f'{overdue_count} overdue maintenance items')
                recommended_actions.append('Schedule overdue maintenance immediately')

            # 2. Check odometer-based due maintenance
            odometer_due = FleetMaintenanceRecord.objects.filter(
                tenant=self.tenant,
                vehicle=vehicle,
                next_due_odometer_km__isnull=False,
                next_due_odometer_km__lte=vehicle.current_odometer_km
                if hasattr(vehicle, 'current_odometer_km')
                else 999999,
            ).count()

            if odometer_due > 0:
                risk_score += min(odometer_due * 10, 30)
                risk_factors.append(f'{odometer_due} odometer-based services due')
                recommended_actions.append('Schedule odometer-based maintenance')

            # 3. Check open work orders
            open_work_orders = FleetMaintenanceWorkOrder.objects.filter(
                tenant=self.tenant, vehicle=vehicle, status__in=['DRAFT', 'APPROVED']
            ).count()

            if open_work_orders > 0:
                risk_score += min(open_work_orders * 5, 15)
                risk_factors.append(f'{open_work_orders} open work orders')

            # 4. Check recent breakdowns
            recent_breakdowns = FleetMaintenanceRecord.objects.filter(
                tenant=self.tenant,
                vehicle=vehicle,
                category__in=['REPAIR', 'ENGINE', 'BRAKES', 'ELECTRICAL'],
                service_date__gte=timezone.localdate() - timedelta(days=90),
            ).count()

            if recent_breakdowns >= 3:
                risk_score += 25
                risk_factors.append(f'{recent_breakdowns} breakdowns in 90 days')
                recommended_actions.append('Investigate recurring failure pattern')
            elif recent_breakdowns > 0:
                risk_score += recent_breakdowns * 5
                risk_factors.append(f'{recent_breakdowns} recent breakdown(s)')

            # 5. Check vehicle age and mileage
            if vehicle.expected_km_per_litre:
                # Check fuel efficiency trend
                from .models import TripExpenseLine

                recent_fuel = TripExpenseLine.objects.filter(
                    tenant=self.tenant, vehicle=vehicle, category='FUEL', status__in=['APPROVED', 'SUBMITTED']
                ).order_by('-incurred_at')[:5]

                if recent_fuel.count() >= 3:
                    # Would calculate actual vs expected kmpl
                    pass

            # 6. Check tyre condition
            from .models import Tyre

            tyres = Tyre.objects.filter(vehicle=vehicle, status__in=['FITTED', 'IN_STORE'])
            worn_tyres = 0
            for tyre in tyres:
                if tyre.current_tread_depth_mm and tyre.tyre_model:
                    if tyre.current_tread_depth_mm < (tyre.tyre_model.original_tread_depth_mm * Decimal('0.3')):
                        worn_tyres += 1

            if worn_tyres >= 2:
                risk_score += 15
                risk_factors.append(f'{worn_tyres} tyres worn below 30% tread')
                recommended_actions.append('Schedule tyre replacement')
            elif worn_tyres > 0:
                risk_score += worn_tyres * 5
                risk_factors.append(f'{worn_tyres} tyre(s) wearing thin')

            # 7. Check document expiries
            from .models import FleetVehicleDocument

            expiring_docs = FleetVehicleDocument.objects.filter(
                tenant=self.tenant, vehicle=vehicle, expires_on__lt=timezone.localdate() + timedelta(days=30)
            ).count()

            if expiring_docs > 0:
                risk_score += min(expiring_docs * 3, 12)
                risk_factors.append(f'{expiring_docs} documents expiring within 30 days')
                recommended_actions.append('Renew expiring documents')

            # Determine risk level
            if risk_score >= 70:
                risk_level = 'CRITICAL'
            elif risk_score >= 50:
                risk_level = 'HIGH'
            elif risk_score >= 30:
                risk_level = 'MEDIUM'
            elif risk_score >= 15:
                risk_level = 'LOW'
            else:
                risk_level = 'MINIMAL'

            # Add default recommendation if none
            if not recommended_actions:
                recommended_actions.append('No immediate action required - continue routine monitoring')

            # Get recommended workshop
            from .models import MaintenanceWorkOrderTemplate

            template = MaintenanceWorkOrderTemplate.objects.filter(
                tenant=self.tenant, vehicle_type=vehicle.vehicle_type, is_active=True
            ).first()

            workshop = template.default_workshop if template else 'Default workshop'

            recommendations.append(
                {
                    'vehicle_id': str(vehicle.id),
                    'vehicle_reg': vehicle.registration_number,
                    'vehicle_type': vehicle.vehicle_type,
                    'make_model': vehicle.make_model,
                    'current_odometer': str(vehicle.current_odometer_km)
                    if hasattr(vehicle, 'current_odometer_km')
                    else None,
                    'risk_score': min(risk_score, 100),
                    'risk_level': risk_level,
                    'risk_factors': risk_factors,
                    'recommended_actions': recommended_actions,
                    'recommended_workshop': workshop,
                    'next_service_due': str(overdue_records.first().next_due_date) if overdue_count > 0 else None,
                    'overdue_count': overdue_count,
                }
            )

        # Sort by risk score descending
        recommendations.sort(key=lambda x: x['risk_score'], reverse=True)
        return recommendations

    def get_vehicle_maintenance_plan(self, vehicle_id, horizon_days=90) -> dict:
        """Get detailed maintenance plan for a specific vehicle."""
        from datetime import timedelta

        from .models import FleetMaintenanceRecord, FleetVehicle, MaintenanceWorkOrderTemplate

        vehicle = get_object_or_404(FleetVehicle.objects.filter(tenant=self.tenant), id=vehicle_id)

        # Get upcoming due maintenance
        horizon_date = timezone.localdate() + timedelta(days=horizon_days)

        due_records = FleetMaintenanceRecord.objects.filter(
            tenant=self.tenant, vehicle=vehicle, next_due_date__lte=horizon_date
        ).order_by('next_due_date')

        odometer_due = FleetMaintenanceRecord.objects.filter(
            tenant=self.tenant,
            vehicle=vehicle,
            next_due_odometer_km__isnull=False,
            next_due_odometer_km__lte=vehicle.current_odometer_km
            if hasattr(vehicle, 'current_odometer_km')
            else 999999,
        ).order_by('next_due_odometer_km')

        # Get applicable templates
        templates = MaintenanceWorkOrderTemplate.objects.filter(
            tenant=self.tenant, vehicle_type=vehicle.vehicle_type, is_active=True
        )

        # Generate schedule
        schedule = []

        for record in due_records:
            schedule.append(
                {
                    'type': 'DATE_BASED',
                    'category': record.category,
                    'description': record.description,
                    'due_date': str(record.next_due_date),
                    'days_until_due': (record.next_due_date - timezone.localdate()).days,
                    'estimated_cost': str(record.cost) if record.cost else None,
                }
            )

        for record in odometer_due:
            current_odo = vehicle.current_odometer_km if hasattr(vehicle, 'current_odometer_km') else 0
            km_until_due = max(0, float(record.next_due_odometer_km) - float(current_odo))
            schedule.append(
                {
                    'type': 'ODOMETER_BASED',
                    'category': record.category,
                    'description': record.description,
                    'due_odometer_km': str(record.next_due_odometer_km),
                    'km_until_due': km_until_due,
                    'estimated_cost': str(record.cost) if record.cost else None,
                }
            )

        # Template-based upcoming
        for template in templates:
            if template.frequency == 'ODOMETER_BASED' and template.odometer_interval_km:
                current_odo = vehicle.current_odometer_km if hasattr(vehicle, 'current_odometer_km') else 0
                next_due = template.odometer_interval_km
                schedule.append(
                    {
                        'type': 'TEMPLATE_ODOMETER',
                        'category': template.category,
                        'description': f'Scheduled: {template.name}',
                        'due_odometer_km': str(next_due),
                        'km_until_due': max(0, int(next_due) - int(current_odo)),
                        'estimated_cost': str(template.estimated_cost) if template.estimated_cost else None,
                        'template_id': str(template.id),
                    }
                )
            elif template.frequency in ['MONTHLY', 'QUARTERLY', 'SEMI_ANNUAL', 'ANNUAL']:
                # Calculate next due date based on last service
                last_service = (
                    FleetMaintenanceRecord.objects.filter(
                        tenant=self.tenant, vehicle=vehicle, category=template.category
                    )
                    .order_by('-service_date')
                    .first()
                )

                if last_service:
                    if template.frequency == 'MONTHLY':
                        next_due = last_service.service_date + timedelta(days=30 * template.frequency_value)
                    elif template.frequency == 'QUARTERLY':
                        next_due = last_service.service_date + timedelta(days=90 * template.frequency_value)
                    elif template.frequency == 'SEMI_ANNUAL':
                        next_due = last_service.service_date + timedelta(days=180 * template.frequency_value)
                    elif template.frequency == 'ANNUAL':
                        next_due = last_service.service_date + timedelta(days=365 * template.frequency_value)
                    else:
                        next_due = None

                    if next_due and next_due <= horizon_date:
                        schedule.append(
                            {
                                'type': 'TEMPLATE_DATE',
                                'category': template.category,
                                'description': f'Scheduled: {template.name}',
                                'due_date': str(next_due),
                                'days_until_due': (next_due - timezone.localdate()).days,
                                'estimated_cost': str(template.estimated_cost) if template.estimated_cost else None,
                                'template_id': str(template.id),
                            }
                        )

        # Sort schedule
        schedule.sort(
            key=lambda x: (
                x.get('days_until_due', 9999)
                if 'days_until_due' in x
                else (x.get('km_until_due', 999999) / 1000)
                if 'km_until_due' in x
                else 9999
            )
        )

        return {
            'vehicle_id': str(vehicle.id),
            'vehicle_reg': vehicle.registration_number,
            'vehicle_type': vehicle.vehicle_type,
            'current_odometer': str(vehicle.current_odometer_km) if hasattr(vehicle, 'current_odometer_km') else None,
            'horizon_days': horizon_days,
            'schedule': schedule,
            'total_items': len(schedule),
            'urgent_items': sum(
                1 for s in schedule if s.get('days_until_due', 9999) <= 7 or s.get('km_until_due', 999999) <= 500
            ),
        }


class MaintenanceAdvisorView(APIView):
    """AI Maintenance Advisor API - Ranks vehicles by failure risk and recommends service actions."""

    def get(self, request):
        tenant = getattr(request, 'tenant', None)

        vehicle_ids = request.query_params.get('vehicle_ids')
        if vehicle_ids:
            vehicle_ids = [v.strip() for v in vehicle_ids.split(',')]

        advisor = MaintenanceAdvisor(request.tenant)
        recommendations = advisor.analyze_fleet_health(vehicle_ids)

        return Response(
            {
                'total_vehicles_analyzed': len(recommendations),
                'critical_count': sum(1 for r in recommendations if r['risk_level'] == 'CRITICAL'),
                'high_count': sum(1 for r in recommendations if r['risk_level'] == 'HIGH'),
                'medium_count': sum(1 for r in recommendations if r['risk_level'] == 'MEDIUM'),
                'low_count': sum(1 for r in recommendations if r['risk_level'] == 'LOW'),
                'minimal_count': sum(1 for r in recommendations if r['risk_level'] == 'MINIMAL'),
                'recommendations': recommendations,
            }
        )

    def post(self, request):
        """Get detailed maintenance plan for specific vehicle."""
        vehicle_id = request.data.get('vehicle_id')
        horizon_days = int(request.data.get('horizon_days', 90))

        if not vehicle_id:
            return Response({'error': 'vehicle_id required'}, status=status.HTTP_400_BAD_REQUEST)

        advisor = MaintenanceAdvisor(request.tenant)
        plan = advisor.get_vehicle_maintenance_plan(vehicle_id, horizon_days)

        return Response(plan)


# =============================================================================
# AI FREIGHT NEGOTIATION ASSISTANT
# =============================================================================


class NegotiationRecommendation:
    """Represents a freight rate negotiation recommendation."""

    def __init__(
        self,
        load_id,
        lane,
        current_rate,
        recommended_rate,
        min_rate,
        max_rate,
        win_probability,
        margin_at_recommended,
        reasoning,
        market_data,
    ):
        self.load_id = load_id
        self.lane = lane
        self.current_rate = current_rate
        self.recommended_rate = recommended_rate
        self.min_rate = min_rate
        self.max_rate = max_rate
        self.win_probability = win_probability
        self.margin_at_recommended = margin_at_recommended
        self.reasoning = reasoning
        self.market_data = market_data


class FreightNegotiationAssistant:
    """AI Freight Negotiation Assistant - Rate comparison and counter-rate suggestions."""

    def __init__(self, tenant, config: AIConfig = None):
        self.tenant = tenant
        self.config = config or AIConfig.from_env()
        self.llm = LLMClient(self.config)

    def analyze_lane_rates(self, origin, destination, vehicle_type, commodity=None, lookback_days=90) -> dict:
        """Analyze historical rates for a lane."""
        from datetime import timedelta

        from .models import FleetTrip, TransportInvoice

        cutoff = timezone.localdate() - timedelta(days=lookback_days)

        # Get completed trips for this lane
        trips = FleetTrip.objects.filter(
            tenant=self.tenant,
            origin__icontains=origin,
            destination__icontains=destination,
            status='COMPLETED',
            ends_at__gte=cutoff,
        ).select_related('transport_order', 'transport_order__customer')

        if vehicle_type:
            trips = trips.filter(vehicle__vehicle_type=vehicle_type)

        if commodity:
            trips = trips.filter(transport_order__cargo_description__icontains=commodity)

        # Get rates from invoices
        trip_ids = trips.values_list('id', flat=True)
        invoices = TransportInvoice.objects.filter(
            tenant=self.tenant, trip_id__in=trip_ids, status__in=['ISSUED', 'PAID', 'PARTIALLY_PAID']
        ).select_related('order', 'order__customer')

        if not invoices.exists():
            return {
                'lane': f'{origin} → {destination}',
                'vehicle_type': vehicle_type,
                'sample_size': 0,
                'avg_rate_per_km': None,
                'min_rate_per_km': None,
                'max_rate_per_km': None,
                'std_dev': None,
                'recent_trend': 'insufficient_data',
            }

        # Calculate rates
        rates_data = []
        for inv in invoices:
            if inv.trip and inv.trip.route_distance_m:
                distance_km = Decimal(str(inv.trip.route_distance_m)) / Decimal('1000')
                if distance_km > 0:
                    rate_per_km = (inv.amount / distance_km).quantize(Decimal('0.01'))
                    rates_data.append(
                        {
                            'rate_per_km': rate_per_km,
                            'amount': inv.amount,
                            'distance_km': distance_km,
                            'date': inv.invoice_date,
                            'customer': inv.customer.name if inv.customer else None,
                        }
                    )

        if not rates_data:
            return {'sample_size': 0}

        # Calculate statistics
        rates = [r['rate_per_km'] for r in rates_data]
        avg_rate = sum(rates) / len(rates)
        min_rate = min(rates)
        max_rate = max(rates)

        # Std deviation
        variance = sum((r - avg_rate) ** 2 for r in rates) / len(rates)
        std_dev = Decimal(str(variance**0.5))

        # Recent trend (last 30 days vs previous 30 days)
        recent_cutoff = timezone.localdate() - timedelta(days=30)
        recent_rates = [r['rate_per_km'] for r in rates_data if r['date'] >= recent_cutoff]
        prev_rates = [r['rate_per_km'] for r in rates_data if r['date'] < recent_cutoff]

        trend = 'stable'
        if recent_rates and prev_rates:
            recent_avg = sum(recent_rates) / len(recent_rates)
            prev_avg = sum(prev_rates) / len(prev_rates)
            change_pct = float((recent_avg - prev_avg) / prev_avg * 100)
            if change_pct > 5:
                trend = 'increasing'
            elif change_pct < -5:
                trend = 'decreasing'

        return {
            'lane': f'{origin} → {destination}',
            'vehicle_type': vehicle_type,
            'commodity': commodity,
            'sample_size': len(rates),
            'avg_rate_per_km': avg_rate.quantize(Decimal('0.01')),
            'min_rate_per_km': min_rate.quantize(Decimal('0.01')),
            'max_rate_per_km': max_rate.quantize(Decimal('0.01')),
            'std_dev': std_dev.quantize(Decimal('0.01')),
            'recent_trend': trend,
            'recent_avg': sum(recent_rates) / len(recent_rates) if recent_rates else None,
            'percentiles': {
                'p25': sorted(rates)[len(rates) // 4].quantize(Decimal('0.01')),
                'p50': sorted(rates)[len(rates) // 2].quantize(Decimal('0.01')),
                'p75': sorted(rates)[3 * len(rates) // 4].quantize(Decimal('0.01')),
            },
            'customer_breakdown': self._get_customer_breakdown(rates_data),
        }

    def _get_customer_breakdown(self, rates_data):
        """Breakdown rates by customer."""
        from collections import defaultdict

        cust_rates = defaultdict(list)
        for r in rates_data:
            if r['customer']:
                cust_rates[r['customer']].append(r['rate_per_km'])

        result = {}
        for cust, rates in cust_rates.items():
            avg = sum(rates) / len(rates)
            result[cust] = {
                'count': len(rates),
                'avg_rate': (sum(rates) / len(rates)).quantize(Decimal('0.01')),
                'min_rate': min(rates).quantize(Decimal('0.01')),
                'max_rate': max(rates).quantize(Decimal('0.01')),
            }
        return result

    def recommend_counter_rate(self, load_data: dict) -> NegotiationRecommendation:
        """Recommend counter-rate for a load bid/negotiation."""

        load_id = load_data.get('load_id')
        origin = load_data.get('origin')
        destination = load_data.get('destination')
        vehicle_type = load_data.get('vehicle_type')
        commodity = load_data.get('commodity')
        distance_km = Decimal(str(load_data.get('distance_km', 0)))
        customer_rate = Decimal(str(load_data.get('customer_rate', 0)))  # What customer offers
        our_cost = Decimal(str(load_data.get('our_cost', 0)))  # Our estimated cost
        min_margin_pct = Decimal(str(load_data.get('min_margin_pct', '15')))  # Minimum margin %

        # Get lane analysis
        lane_analysis = self.analyze_lane_rates(origin, destination, vehicle_type, commodity)

        if lane_analysis['sample_size'] == 0:
            # No historical data - use cost-plus
            min_acceptable = our_cost * (Decimal('1') + min_margin_pct / Decimal('100'))
            recommended = min_acceptable * Decimal('1.1')  # 10% buffer

            return NegotiationRecommendation(
                load_id=load_id,
                lane=f'{origin} → {destination}',
                current_rate=customer_rate,
                recommended_rate=recommended.quantize(Decimal('0.01')),
                min_rate=min_acceptable.quantize(Decimal('0.01')),
                max_rate=(customer_rate * Decimal('1.2')).quantize(Decimal('0.01')) if customer_rate else None,
                win_probability=0.5,
                margin_at_recommended=((recommended - our_cost) / recommended * 100).quantize(Decimal('0.01'))
                if recommended > 0
                else Decimal('0'),
                reasoning='Insufficient historical data. Using cost-plus pricing with 10% buffer over minimum margin.',
                market_data=lane_analysis,
            )

        # Calculate based on market data
        avg_market = lane_analysis['avg_rate_per_km']
        p25 = lane_analysis['percentiles']['p25']
        p50 = lane_analysis['percentiles']['p50']
        p75 = lane_analysis['percentiles']['p75']

        # Our cost per km
        cost_per_km = (our_cost / distance_km).quantize(Decimal('0.01')) if distance_km > 0 else Decimal('0')
        min_acceptable_per_km = cost_per_km * (Decimal('1') + min_margin_pct / Decimal('100'))

        # Determine recommended rate based on strategy
        # If customer rate is above market, we can accept
        # If below market, we need to counter

        if customer_rate > 0:
            customer_per_km = (
                (customer_rate / distance_km).quantize(Decimal('0.01')) if distance_km > 0 else Decimal('0')
            )

            if customer_per_km >= p75:
                # Customer offering above 75th percentile - good deal
                recommended = customer_rate
                win_prob = 0.9
            elif customer_per_km >= p50:
                # Customer offering above median - acceptable
                recommended = customer_rate
                win_prob = 0.75
            elif customer_per_km >= p25:
                # Below median but above 25th percentile - slight counter
                recommended = (Decimal(str(p50)) * distance_km).quantize(Decimal('0.01'))
                win_prob = 0.6
            else:
                # Below 25th percentile - aggressive counter
                recommended = (Decimal(str(p50)) * distance_km).quantize(Decimal('0.01'))
                win_prob = 0.4
        else:
            # No customer rate yet - propose based on market
            recommended = (Decimal(str(p50)) * distance_km).quantize(Decimal('0.01'))
            win_prob = 0.5

        # Ensure minimum margin
        min_total = our_cost * (Decimal('1') + min_margin_pct / Decimal('100'))
        if recommended < min_total:
            recommended = min_total.quantize(Decimal('0.01'))
            win_prob = max(0.2, win_prob - 0.2)

        # Max rate - don't exceed market max by much
        max_rate = (lane_analysis['max_rate_per_km'] * distance_km * Decimal('1.05')).quantize(Decimal('0.01'))
        recommended = min(recommended, max_rate)

        margin_at_recommended = (
            ((recommended - our_cost) / recommended * 100).quantize(Decimal('0.01'))
            if recommended > 0
            else Decimal('0')
        )

        # Build reasoning
        reasoning_parts = []
        reasoning_parts.append(f'Lane: {lane_analysis["lane"]} ({lane_analysis["sample_size"]} historical trips)')
        reasoning_parts.append(
            f'Market rate range: ₹{lane_analysis["min_rate_per_km"]}-{lane_analysis["max_rate_per_km"]}/km (avg ₹{lane_analysis["avg_rate_per_km"]}/km)'
        )
        reasoning_parts.append(f'Our cost: ₹{our_cost:,.0f} ({cost_per_km}/km)')
        reasoning_parts.append(f'Min margin required: {min_margin_pct}%')
        reasoning_parts.append(f'Trend: {lane_analysis["recent_trend"]}')

        return NegotiationRecommendation(
            load_id=load_id,
            lane=f'{origin} → {destination}',
            current_rate=customer_rate,
            recommended_rate=recommended,
            min_rate=min_total.quantize(Decimal('0.01')),
            max_rate=max_rate,
            win_probability=win_prob,
            margin_at_recommended=margin_at_recommended,
            reasoning='; '.join(reasoning_parts),
            market_data=lane_analysis,
        )

    def batch_analyze_loads(self, loads: list) -> list[NegotiationRecommendation]:
        """Analyze multiple loads for negotiation."""
        return [self.recommend_counter_rate(load) for load in loads]


class FreightNegotiationAssistantView(APIView):
    """AI Freight Negotiation Assistant API - Rate analysis and counter-rate recommendations."""

    def post(self, request):
        tenant = getattr(request, 'tenant', None)

        action = request.data.get('action', 'recommend')

        if action == 'analyze_lane':
            origin = request.data.get('origin')
            destination = request.data.get('destination')
            vehicle_type = request.data.get('vehicle_type')
            commodity = request.data.get('commodity')
            lookback_days = int(request.data.get('lookback_days', 90))

            if not origin or not destination:
                return Response({'error': 'origin and destination required'}, status=status.HTTP_400_BAD_REQUEST)

            assistant = FreightNegotiationAssistant(request.tenant)
            analysis = assistant.analyze_lane_rates(origin, destination, vehicle_type, commodity, lookback_days)

            return Response(analysis)

        elif action == 'recommend':
            load_data = request.data.get('load', {})
            if not load_data:
                return Response({'error': 'load data required'}, status=status.HTTP_400_BAD_REQUEST)

            assistant = FreightNegotiationAssistant(request.tenant)
            recommendation = assistant.recommend_counter_rate(load_data)

            return Response(
                {
                    'load_id': str(recommendation.load_id),
                    'lane': recommendation.lane,
                    'current_rate': str(recommendation.current_rate),
                    'recommended_rate': str(recommendation.recommended_rate),
                    'min_rate': str(recommendation.min_rate),
                    'max_rate': str(recommendation.max_rate) if recommendation.max_rate else None,
                    'win_probability': recommendation.win_probability,
                    'margin_at_recommended': str(recommendation.margin_at_recommended),
                    'reasoning': recommendation.reasoning,
                    'market_data': recommendation.market_data,
                }
            )

        elif action == 'batch_recommend':
            loads = request.data.get('loads', [])
            if not loads:
                return Response({'error': 'loads array required'}, status=status.HTTP_400_BAD_REQUEST)

            assistant = FreightNegotiationAssistant(request.tenant)
            recommendations = assistant.batch_analyze_loads(loads)

            return Response(
                {
                    'recommendations': [
                        {
                            'load_id': str(r.load_id),
                            'lane': r.lane,
                            'current_rate': str(r.current_rate),
                            'recommended_rate': str(r.recommended_rate),
                            'min_rate': str(r.min_rate),
                            'max_rate': str(r.max_rate) if r.max_rate else None,
                            'win_probability': r.win_probability,
                            'margin_at_recommended': str(r.margin_at_recommended),
                            'reasoning': r.reasoning,
                        }
                        for r in recommendations
                    ],
                }
            )

        return Response({'error': 'Invalid action'}, status=status.HTTP_400_BAD_REQUEST)


# Add to imports
from rest_framework.views import APIView
