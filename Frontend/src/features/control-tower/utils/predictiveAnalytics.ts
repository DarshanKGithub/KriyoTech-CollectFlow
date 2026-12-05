// Control Tower - Predictive Analytics Foundation
// AI/ML prediction engine for logistics operations

import type {
  Prediction,
  PredictionType,
  PredictionFactor,
  VehicleLocation,
  LocationPoint,
  Shipment,
  ShipmentException,
  Alert,
} from "../types";

// ============================================
// PREDICTION MODEL INTERFACES
// ============================================

export interface PredictionModel {
  id: string;
  name: string;
  type: PredictionType;
  version: string;
  description: string;
  features: string[];
  targetVariable: string;
  trainingDataRequirements: string[];
  accuracy?: number;
  lastTrained?: string;
  isActive: boolean;
}

export interface FeatureVector {
  [key: string]: number | string | boolean;
}

export interface PredictionResult {
  prediction: string;
  confidence: number;
  factors: PredictionFactor[];
  recommendedActions: string[];
  modelId: string;
  timestamp: string;
}

// ============================================
// PREDICTION MODELS REGISTRY
// ============================================

export const predictionModels: PredictionModel[] = [
  {
    id: "delay-risk-v1",
    name: "Delivery Delay Risk Predictor",
    type: "delay_risk",
    version: "1.0.0",
    description:
      "Predicts probability of shipment delay based on current conditions",
    features: [
      "current_progress_percentage",
      "time_remaining_hours",
      "vehicle_speed_kmh",
      "traffic_congestion_level",
      "weather_severity",
      "historical_route_reliability",
      "driver_experience_years",
      "vehicle_age_years",
      "time_of_day",
      "day_of_week",
    ],
    targetVariable: "delay_probability",
    trainingDataRequirements: [
      "historical_trips_with_actual_vs_planned_times",
      "traffic_data",
      "weather_data",
      "vehicle_telemetry",
    ],
    accuracy: 0.82,
    lastTrained: "2024-01-15",
    isActive: true,
  },
  {
    id: "breakdown-risk-v1",
    name: "Vehicle Breakdown Risk Predictor",
    type: "breakdown_risk",
    version: "1.0.0",
    description: "Predicts probability of vehicle breakdown in next 48 hours",
    features: [
      "vehicle_age_years",
      "mileage_since_last_service",
      "days_since_last_service",
      "recent_fault_codes_count",
      "fuel_efficiency_trend",
      "engine_hours",
      "operating_temperature_avg",
      "vibration_levels",
      "oil_pressure",
      "coolant_level",
    ],
    targetVariable: "breakdown_probability_48h",
    trainingDataRequirements: [
      "vehicle_maintenance_history",
      "telemetry_data",
      "breakdown_incidents",
      "service_records",
    ],
    accuracy: 0.78,
    lastTrained: "2024-01-10",
    isActive: true,
  },
  {
    id: "maintenance-due-v1",
    name: "Predictive Maintenance Scheduler",
    type: "maintenance_due",
    version: "1.0.0",
    description: "Predicts optimal maintenance timing based on usage patterns",
    features: [
      "mileage_since_last_service",
      "engine_hours_since_service",
      "days_since_last_service",
      "operating_conditions_severity",
      "fuel_consumption_rate",
      "load_factor_average",
      "terrain_type_distribution",
      "driver_behavior_score",
    ],
    targetVariable: "optimal_service_date",
    trainingDataRequirements: [
      "service_history",
      "vehicle_usage_patterns",
      "component_failure_data",
    ],
    accuracy: 0.85,
    lastTrained: "2024-01-12",
    isActive: true,
  },
  {
    id: "fuel-shortage-v1",
    name: "Fuel Shortage Predictor",
    type: "fuel_shortage",
    version: "1.0.0",
    description: "Predicts when vehicle will run low on fuel",
    features: [
      "current_fuel_level_percent",
      "average_consumption_kmpl",
      "distance_to_destination_km",
      "distance_to_nearest_fuel_station_km",
      "planned_route_fuel_stations",
      "vehicle_fuel_tank_capacity_liters",
    ],
    targetVariable: "fuel_depletion_eta",
    trainingDataRequirements: [
      "fuel_consumption_history",
      "route_data",
      "fuel_station_locations",
    ],
    accuracy: 0.91,
    lastTrained: "2024-01-08",
    isActive: true,
  },
  {
    id: "driver-fatigue-v1",
    name: "Driver Fatigue Risk Predictor",
    type: "driver_fatigue",
    version: "1.0.0",
    description: "Predicts driver fatigue risk based on hours and patterns",
    features: [
      "hours_driven_today",
      "hours_driven_this_week",
      "consecutive_driving_days",
      "last_break_duration_minutes",
      "time_since_last_break_hours",
      "night_driving_hours",
      "sleep_quality_score",
      "caffeine_consumption",
    ],
    targetVariable: "fatigue_risk_score",
    trainingDataRequirements: [
      "driver_logs",
      "break_patterns",
      "incident_reports",
      "biometric_data (optional)",
    ],
    accuracy: 0.75,
    lastTrained: "2024-01-05",
    isActive: true,
  },
  {
    id: "route-congestion-v1",
    name: "Route Congestion Predictor",
    type: "route_congestion",
    version: "1.0.0",
    description: "Predicts traffic congestion on planned routes",
    features: [
      "route_segments",
      "time_of_day",
      "day_of_week",
      "historical_speed_data",
      "incident_reports",
      "construction_zones",
      "weather_conditions",
      "special_events",
    ],
    targetVariable: "congestion_level",
    trainingDataRequirements: [
      "historical_traffic_data",
      "incident_database",
      "event_calendars",
      "weather_history",
    ],
    accuracy: 0.88,
    lastTrained: "2024-01-14",
    isActive: true,
  },
  {
    id: "weather-impact-v1",
    name: "Weather Impact Predictor",
    type: "weather_impact",
    version: "1.0.0",
    description: "Predicts weather impact on delivery times",
    features: [
      "precipitation_probability",
      "precipitation_intensity",
      "wind_speed",
      "visibility_km",
      "temperature",
      "road_surface_condition",
      "route_elevation_profile",
      "vehicle_type",
    ],
    targetVariable: "delay_minutes_due_to_weather",
    trainingDataRequirements: [
      "weather_history",
      "delivery_performance_by_weather",
      "road_condition_reports",
    ],
    accuracy: 0.79,
    lastTrained: "2024-01-09",
    isActive: true,
  },
  {
    id: "capacity-shortage-v1",
    name: "Capacity Shortage Predictor",
    type: "capacity_shortage",
    version: "1.0.0",
    description: "Predicts fleet capacity shortages for upcoming periods",
    features: [
      "upcoming_bookings_count",
      "available_vehicles_count",
      "vehicles_in_maintenance",
      "average_trip_duration",
      "seasonal_demand_factor",
      "historical_utilization_rate",
      "driver_availability",
    ],
    targetVariable: "capacity_gap",
    trainingDataRequirements: [
      "booking_history",
      "fleet_availability_history",
      "seasonal_patterns",
    ],
    accuracy: 0.83,
    lastTrained: "2024-01-11",
    isActive: true,
  },
  {
    id: "cost-overrun-v1",
    name: "Trip Cost Overrun Predictor",
    type: "cost_overrun",
    version: "1.0.0",
    description: "Predicts if trip will exceed budgeted cost",
    features: [
      "planned_distance_km",
      "planned_fuel_cost",
      "current_fuel_price",
      "toll_costs",
      "driver_rate",
      "vehicle_efficiency",
      "load_weight",
      "route_difficulty",
    ],
    targetVariable: "cost_variance_percentage",
    trainingDataRequirements: [
      "trip_cost_history",
      "fuel_price_history",
      "toll_data",
    ],
    accuracy: 0.81,
    lastTrained: "2024-01-13",
    isActive: true,
  },
  {
    id: "sla-breach-v1",
    name: "SLA Breach Predictor",
    type: "sla_breach",
    version: "1.0.0",
    description: "Predicts probability of SLA breach for shipments",
    features: [
      "shipment_priority",
      "time_remaining_to_sla",
      "current_progress",
      "vehicle_reliability_score",
      "route_reliability_score",
      "weather_risk_score",
      "traffic_risk_score",
      "exception_count",
    ],
    targetVariable: "sla_breach_probability",
    trainingDataRequirements: [
      "sla_performance_history",
      "shipment_tracking_data",
      "exception_records",
    ],
    accuracy: 0.86,
    lastTrained: "2024-01-16",
    isActive: true,
  },
];

// ============================================
// FEATURE EXTRACTION
// ============================================

export function extractDelayRiskFeatures(
  shipment: Shipment,
  vehicle?: VehicleLocation,
): FeatureVector {
  const now = new Date();
  const deliveryDue = new Date(shipment.deliveryDueAt);
  const timeRemainingHours =
    (deliveryDue.getTime() - now.getTime()) / (1000 * 60 * 60);

  return {
    current_progress_percentage: shipment.progress,
    time_remaining_hours: Math.max(0, timeRemainingHours),
    vehicle_speed_kmh: vehicle?.speed || 0,
    traffic_congestion_level: getTrafficLevel(
      vehicle?.latitude,
      vehicle?.longitude,
    ),
    weather_severity: getWeatherSeverity(vehicle?.latitude, vehicle?.longitude),
    historical_route_reliability: getRouteReliability(
      shipment.origin,
      shipment.destination,
    ),
    driver_experience_years: 5, // Would come from driver profile
    vehicle_age_years: 3, // Would come from vehicle profile
    time_of_day: now.getHours(),
    day_of_week: now.getDay(),
  };
}

export function extractBreakdownRiskFeatures(
  vehicle: VehicleLocation,
): FeatureVector {
  return {
    vehicle_age_years: 3,
    mileage_since_last_service: 5000,
    days_since_last_service: 60,
    recent_fault_codes_count: 0,
    fuel_efficiency_trend: 1.0,
    engine_hours: 2000,
    operating_temperature_avg: 90,
    vibration_levels: 0.5,
    oil_pressure: 4.5,
    coolant_level: 100,
  };
}

export function extractMaintenanceDueFeatures(
  vehicle: VehicleLocation,
): FeatureVector {
  return {
    mileage_since_last_service: 5000,
    engine_hours_since_service: 200,
    days_since_last_service: 60,
    operating_conditions_severity: 0.5,
    fuel_consumption_rate: 2.5,
    load_factor_average: 0.7,
    terrain_type_distribution: 0.3,
    driver_behavior_score: 0.8,
  };
}

export function extractFuelShortageFeatures(
  vehicle: VehicleLocation,
  shipment?: Shipment,
): FeatureVector {
  return {
    current_fuel_level_percent: vehicle.fuelLevel || 50,
    average_consumption_kmpl: 4.5,
    distance_to_destination_km: shipment
      ? calculateDistance(vehicle, shipment.destination)
      : 100,
    distance_to_nearest_fuel_station_km: 15,
    planned_route_fuel_stations: 3,
    vehicle_fuel_tank_capacity_liters: 300,
  };
}

export function extractDriverFatigueFeatures(driverId: string): FeatureVector {
  return {
    hours_driven_today: 8,
    hours_driven_this_week: 40,
    consecutive_driving_days: 5,
    last_break_duration_minutes: 30,
    time_since_last_break_hours: 2,
    night_driving_hours: 2,
    sleep_quality_score: 0.7,
    caffeine_consumption: 2,
  };
}

export function extractRouteCongestionFeatures(
  origin: LocationPoint,
  destination: LocationPoint,
): FeatureVector {
  const now = new Date();
  return {
    route_segments: 5,
    time_of_day: now.getHours(),
    day_of_week: now.getDay(),
    historical_speed_data: 45,
    incident_reports: 0,
    construction_zones: 0,
    weather_conditions: 1,
    special_events: 0,
  };
}

export function extractWeatherImpactFeatures(
  lat: number,
  lng: number,
): FeatureVector {
  return {
    precipitation_probability: 0.2,
    precipitation_intensity: 0.1,
    wind_speed: 10,
    visibility_km: 10,
    temperature: 25,
    road_surface_condition: 1,
    route_elevation_profile: 0,
    vehicle_type: "truck",
  };
}

export function extractCapacityShortageFeatures(): FeatureVector {
  return {
    upcoming_bookings_count: 50,
    available_vehicles_count: 40,
    vehicles_in_maintenance: 5,
    average_trip_duration: 24,
    seasonal_demand_factor: 1.2,
    historical_utilization_rate: 0.75,
    driver_availability: 45,
  };
}

export function extractCostOverrunFeatures(shipment: Shipment): FeatureVector {
  return {
    planned_distance_km: 500,
    planned_fuel_cost: 15000,
    current_fuel_price: 95,
    toll_costs: 2000,
    driver_rate: 500,
    vehicle_efficiency: 4.5,
    load_weight: 10000,
    route_difficulty: 0.3,
  };
}

export function extractSLABreachFeatures(
  shipment: Shipment,
  exceptions: ShipmentException[],
): FeatureVector {
  const now = new Date();
  const deliveryDue = new Date(shipment.deliveryDueAt);
  const timeRemainingHours =
    (deliveryDue.getTime() - now.getTime()) / (1000 * 60 * 60);

  return {
    shipment_priority:
      shipment.priority === "critical"
        ? 3
        : shipment.priority === "high"
          ? 2
          : 1,
    time_remaining_to_sla: Math.max(0, timeRemainingHours),
    current_progress: shipment.progress,
    vehicle_reliability_score: 0.85,
    route_reliability_score: 0.8,
    weather_risk_score: 0.2,
    traffic_risk_score: 0.3,
    exception_count: exceptions.filter((e) => e.shipmentId === shipment.id)
      .length,
  };
}

// ============================================
// HELPER FUNCTIONS (Mock implementations)
// ============================================

function getTrafficLevel(lat?: number, lng?: number): number {
  // In real implementation, call traffic API
  return Math.random() * 10;
}

function getWeatherSeverity(lat?: number, lng?: number): number {
  // In real implementation, call weather API
  return Math.random() * 5;
}

function getRouteReliability(
  origin: LocationPoint,
  destination: LocationPoint,
): number {
  // In real implementation, calculate from historical data
  return 0.85;
}

function calculateDistance(
  vehicle: VehicleLocation,
  destination: LocationPoint,
): number {
  const R = 6371;
  const dLat = ((destination.latitude - vehicle.latitude) * Math.PI) / 180;
  const dLng = ((destination.longitude - vehicle.longitude) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos((vehicle.latitude * Math.PI) / 180) *
      Math.cos((destination.latitude * Math.PI) / 180) *
      Math.sin(dLng / 2) *
      Math.sin(dLng / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return R * c;
}

// ============================================
// PREDICTION ENGINE
// ============================================

export class PredictionEngine {
  private models: Map<string, PredictionModel> = new Map();
  private cache: Map<string, { result: PredictionResult; expiresAt: number }> =
    new Map();
  private cacheTTL = 5 * 60 * 1000; // 5 minutes

  constructor() {
    predictionModels.forEach((model) => {
      if (model.isActive) {
        this.models.set(model.id, model);
      }
    });
  }

  async predict(
    modelId: string,
    features: FeatureVector,
  ): Promise<PredictionResult | null> {
    const model = this.models.get(modelId);
    if (!model) {
      console.warn(`Model ${modelId} not found`);
      return null;
    }

    // Check cache
    const cacheKey = `${modelId}:${JSON.stringify(features)}`;
    const cached = this.cache.get(cacheKey);
    if (cached && cached.expiresAt > Date.now()) {
      return cached.result;
    }

    // In real implementation, call ML model service
    // For now, return mock prediction
    const result = this.mockPredict(model, features);

    // Cache result
    this.cache.set(cacheKey, { result, expiresAt: Date.now() + this.cacheTTL });

    return result;
  }

  private mockPredict(
    model: PredictionModel,
    features: FeatureVector,
  ): PredictionResult {
    // Mock prediction logic based on model type
    let prediction = "";
    let confidence = 0.75 + Math.random() * 0.2;
    const factors: PredictionFactor[] = [];
    const recommendedActions: string[] = [];

    switch (model.type) {
      case "delay_risk": {
        const progress = features.current_progress_percentage as number;
        const timeRemaining = features.time_remaining_hours as number;
        const traffic = features.traffic_congestion_level as number;
        const weather = features.weather_severity as number;

        const delayProbability = Math.min(
          0.95,
          ((100 - progress) / 100) * 0.5 +
            (traffic / 10) * 0.3 +
            (weather / 5) * 0.2,
        );
        prediction = `${Math.round(delayProbability * 100)}% probability of delay`;
        confidence = 0.7 + delayProbability * 0.2;

        if (delayProbability > 0.5) {
          factors.push({
            name: "Low Progress",
            value: `${progress}%`,
            impact: "high",
            description: "Shipment progress is behind schedule",
          });
          recommendedActions.push(
            "Contact driver for status update",
            "Consider alternative route",
          );
        }
        if (traffic > 5) {
          factors.push({
            name: "High Traffic",
            value: `${traffic}/10`,
            impact: "medium",
            description: "Significant traffic congestion detected",
          });
          recommendedActions.push("Reroute vehicle to avoid congestion");
        }
        if (weather > 3) {
          factors.push({
            name: "Adverse Weather",
            value: `${weather}/5`,
            impact: "medium",
            description: "Weather conditions may impact travel time",
          });
        }
        break;
      }
      case "breakdown_risk": {
        const daysSinceService = features.days_since_last_service as number;
        const mileageSinceService =
          features.mileage_since_last_service as number;
        const faultCodes = features.recent_fault_codes_count as number;

        const breakdownProbability = Math.min(
          0.9,
          (daysSinceService / 365) * 0.3 +
            (mileageSinceService / 20000) * 0.4 +
            faultCodes * 0.2,
        );
        prediction = `${Math.round(breakdownProbability * 100)}% probability of breakdown in 48 hours`;
        confidence = 0.7 + breakdownProbability * 0.2;

        if (daysSinceService > 180) {
          factors.push({
            name: "Overdue Service",
            value: `${daysSinceService} days`,
            impact: "high",
            description: "Vehicle has not been serviced in over 6 months",
          });
          recommendedActions.push(
            "Schedule preventive maintenance immediately",
          );
        }
        if (faultCodes > 0) {
          factors.push({
            name: "Active Fault Codes",
            value: faultCodes,
            impact: "high",
            description: "Vehicle has reported fault codes recently",
          });
          recommendedActions.push(
            "Run diagnostic check",
            "Plan for potential roadside assistance",
          );
        }
        break;
      }
      case "maintenance_due": {
        const daysSinceService = features.days_since_last_service as number;
        const mileageSinceService =
          features.mileage_since_last_service as number;

        const urgency = Math.min(
          1,
          (daysSinceService / 180) * 0.5 + (mileageSinceService / 15000) * 0.5,
        );
        const daysUntilDue = Math.max(0, Math.round(180 * (1 - urgency)));
        prediction = `Maintenance recommended in ${daysUntilDue} days`;
        confidence = 0.8;

        if (urgency > 0.7) {
          factors.push({
            name: "High Usage",
            value: `${mileageSinceService} km`,
            impact: "high",
            description:
              "Vehicle has accumulated significant mileage since last service",
          });
          recommendedActions.push("Schedule maintenance within 7 days");
        }
        break;
      }
      case "fuel_shortage": {
        const fuelLevel = features.current_fuel_level_percent as number;
        const distanceToDest = features.distance_to_destination_km as number;
        const consumption = features.average_consumption_kmpl as number;
        const tankCapacity =
          features.vehicle_fuel_tank_capacity_liters as number;

        const rangeKm = (fuelLevel / 100) * tankCapacity * consumption;
        const willRunOut = rangeKm < distanceToDest;
        prediction = willRunOut
          ? "Fuel shortage risk before destination"
          : "Sufficient fuel for journey";
        confidence = 0.9;

        if (willRunOut) {
          factors.push({
            name: "Low Fuel Range",
            value: `${Math.round(rangeKm)} km`,
            impact: "high",
            description: "Current fuel insufficient for remaining distance",
          });
          recommendedActions.push(
            "Direct driver to nearest fuel station",
            "Consider fuel delivery service",
          );
        }
        break;
      }
      case "driver_fatigue": {
        const hoursToday = features.hours_driven_today as number;
        const hoursWeek = features.hours_driven_this_week as number;
        const timeSinceBreak = features.time_since_last_break_hours as number;

        const fatigueRisk = Math.min(
          1,
          (hoursToday / 10) * 0.4 +
            (hoursWeek / 60) * 0.3 +
            (timeSinceBreak / 4) * 0.3,
        );
        prediction = `${Math.round(fatigueRisk * 100)}% fatigue risk`;
        confidence = 0.75;

        if (fatigueRisk > 0.6) {
          factors.push({
            name: "Extended Driving",
            value: `${hoursToday}h today`,
            impact: "high",
            description: "Driver has been driving for extended period",
          });
          recommendedActions.push("Mandate rest break", "Consider driver swap");
        }
        break;
      }
      case "capacity_shortage": {
        const bookings = features.upcoming_bookings_count as number;
        const available = features.available_vehicles_count as number;

        const gap = Math.max(0, bookings - available);
        prediction =
          gap > 0
            ? `Capacity shortage of ${gap} vehicles predicted`
            : "Adequate capacity available";
        confidence = 0.8;

        if (gap > 0) {
          factors.push({
            name: "Demand Exceeds Supply",
            value: `${gap} vehicles`,
            impact: "high",
            description: "More bookings than available vehicles",
          });
          recommendedActions.push(
            "Activate backup fleet",
            "Negotiate with marketplace",
            "Prioritize high-value shipments",
          );
        }
        break;
      }
      default:
        prediction = "Prediction generated";
        confidence = 0.7;
    }

    return {
      prediction,
      confidence: Math.round(confidence * 100) / 100,
      factors,
      recommendedActions,
      modelId: model.id,
      timestamp: new Date().toISOString(),
    };
  }

  async generatePrediction(
    targetId: string,
    targetType: "vehicle" | "shipment" | "driver" | "route",
    predictionType: PredictionType,
    context: {
      vehicles: VehicleLocation[];
      shipments: Shipment[];
      exceptions: ShipmentException[];
      alerts: Alert[];
    },
  ): Promise<Prediction | null> {
    const model = predictionModels.find(
      (m) => m.type === predictionType && m.isActive,
    );
    if (!model) return null;

    let features: FeatureVector = {};
    let vehicle: VehicleLocation | undefined;
    let shipment: Shipment | undefined;

    // Extract relevant entities
    if (targetType === "vehicle") {
      vehicle = context.vehicles.find((v) => v.vehicleId === targetId);
    } else if (targetType === "shipment") {
      shipment = context.shipments.find((s) => s.id === targetId);
      const vehicleId = shipment?.vehicleId;
      if (vehicleId) {
        vehicle = context.vehicles.find((v) => v.vehicleId === vehicleId);
      }
    }

    // Extract features based on prediction type
    switch (predictionType) {
      case "delay_risk":
        if (shipment) features = extractDelayRiskFeatures(shipment, vehicle);
        break;
      case "breakdown_risk":
        if (vehicle) features = extractBreakdownRiskFeatures(vehicle);
        break;
      case "maintenance_due":
        if (vehicle) features = extractMaintenanceDueFeatures(vehicle);
        break;
      case "fuel_shortage":
        if (vehicle) features = extractFuelShortageFeatures(vehicle, shipment);
        break;
      case "driver_fatigue":
        if (vehicle?.driverId)
          features = extractDriverFatigueFeatures(vehicle.driverId);
        break;
      case "route_congestion":
        if (shipment)
          features = extractRouteCongestionFeatures(
            shipment.origin,
            shipment.destination,
          );
        break;
      case "weather_impact":
        if (vehicle)
          features = extractWeatherImpactFeatures(
            vehicle.latitude,
            vehicle.longitude,
          );
        break;
      case "capacity_shortage":
        features = extractCapacityShortageFeatures();
        break;
      case "cost_overrun":
        if (shipment) features = extractCostOverrunFeatures(shipment);
        break;
      case "sla_breach":
        if (shipment)
          features = extractSLABreachFeatures(shipment, context.exceptions);
        break;
    }

    const result = await this.predict(model.id, features);
    if (!result) return null;

    return {
      id: `pred-${targetId}-${predictionType}-${Date.now()}`,
      type: predictionType,
      targetId,
      targetType,
      prediction: result.prediction,
      confidence: result.confidence,
      predictedAt: result.timestamp,
      validUntil: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
      factors: result.factors,
      recommendedActions: result.recommendedActions,
      metadata: { modelId: model.id, modelVersion: model.version },
    };
  }

  async generateAllPredictions(context: {
    vehicles: VehicleLocation[];
    shipments: Shipment[];
    exceptions: ShipmentException[];
    alerts: Alert[];
  }): Promise<Prediction[]> {
    const predictions: Prediction[] = [];

    // Generate predictions for each active shipment
    for (const shipment of context.shipments.filter(
      (s) => s.status === "in_transit" || s.status === "at_risk",
    )) {
      const delayPred = await this.generatePrediction(
        shipment.id,
        "shipment",
        "delay_risk",
        context,
      );
      if (delayPred) predictions.push(delayPred);

      const slaPred = await this.generatePrediction(
        shipment.id,
        "shipment",
        "sla_breach",
        context,
      );
      if (slaPred) predictions.push(slaPred);
    }

    // Generate predictions for each vehicle
    for (const vehicle of context.vehicles.filter(
      (v) => v.status === "in_transit" || v.status === "idle",
    )) {
      const breakdownPred = await this.generatePrediction(
        vehicle.vehicleId,
        "vehicle",
        "breakdown_risk",
        context,
      );
      if (breakdownPred) predictions.push(breakdownPred);

      const maintenancePred = await this.generatePrediction(
        vehicle.vehicleId,
        "vehicle",
        "maintenance_due",
        context,
      );
      if (maintenancePred) predictions.push(maintenancePred);

      if (vehicle.fuelLevel !== undefined && vehicle.fuelLevel < 30) {
        const fuelPred = await this.generatePrediction(
          vehicle.vehicleId,
          "vehicle",
          "fuel_shortage",
          context,
        );
        if (fuelPred) predictions.push(fuelPred);
      }
    }

    // Capacity prediction (once)
    const capacityPred = await this.generatePrediction(
      "fleet",
      "route",
      "capacity_shortage",
      context,
    );
    if (capacityPred) predictions.push(capacityPred);

    return predictions.sort((a, b) => b.confidence - a.confidence);
  }

  getModels(): PredictionModel[] {
    return Array.from(this.models.values());
  }

  getModel(modelId: string): PredictionModel | undefined {
    return this.models.get(modelId);
  }

  clearCache(): void {
    this.cache.clear();
  }
}

// ============================================
// SINGLETON INSTANCE
// ============================================

export const predictionEngine = new PredictionEngine();
