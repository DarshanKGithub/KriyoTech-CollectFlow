// Control Tower - Fleet Integration Utilities
// Bridges existing fleet/trip modules with Control Tower

import { fleetService } from "@/services/fleet";
import { format } from "date-fns";
import type { Vehicle, Trip, Driver } from "@/features/fleet/types";
import type {
  VehicleLocation,
  Shipment,
  GPSLocation,
  ShipmentException,
  Alert,
  ExceptionType,
  ExceptionSeverity,
  AlertType,
  AlertSeverity,
  AlertSource,
  DetentionEvent,
  RouteDeviation,
} from "../types";

// ============================================
// VEHICLE TO CONTROL TOWER TRANSFORMERS
// ============================================

export function transformVehicleToLocation(
  vehicle: Vehicle,
  currentTrip?: Trip,
): VehicleLocation {
  return {
    vehicleId: vehicle.id,
    registrationNumber: vehicle.registrationNumber,
    vehicleType: vehicle.model,
    driverId: vehicle.driverId,
    driverName: undefined, // Would need to fetch driver separately
    status: mapVehicleStatus(vehicle.status),
    fuelLevel: vehicle.fuelLevel,
    lastUpdate: new Date().toISOString(), // Would come from GPS tracking
    isMoving: vehicle.status === "active" && !!currentTrip,
    currentTripId: currentTrip?.id,
    latitude: vehicle.currentLocation.latitude,
    longitude: vehicle.currentLocation.longitude,
    accuracy: 10,
    speed: currentTrip ? 45 : 0, // Mock speed
    heading: 0,
    timestamp: new Date().toISOString(),
  };
}

function mapVehicleStatus(
  status: Vehicle["status"],
): VehicleLocation["status"] {
  switch (status) {
    case "active":
      return "in_transit";
    case "inactive":
      return "available";
    case "maintenance":
      return "maintenance";
    case "retired":
      return "offline";
    default:
      return "idle";
  }
}

export function transformVehiclesToLocations(
  vehicles: Vehicle[],
  trips: Trip[],
): VehicleLocation[] {
  const activeTrips = trips.filter((t) => t.status === "in-progress");
  const tripByVehicle = new Map(activeTrips.map((t) => [t.vehicleId, t]));

  return vehicles.map((vehicle) =>
    transformVehicleToLocation(vehicle, tripByVehicle.get(vehicle.id)),
  );
}

// ============================================
// TRIP TO SHIPMENT TRANSFORMERS
// ============================================

export function transformTripToShipment(
  trip: Trip,
  vehicle?: Vehicle,
  driver?: Driver,
): Shipment {
  const progress = calculateTripProgress(trip);
  const exceptions = generateTripExceptions(trip);

  return {
    id: trip.id,
    shipmentNumber: `SHP-${trip.id.slice(0, 8).toUpperCase()}`,
    origin: {
      address: trip.startLocation.address,
      latitude: trip.startLocation.latitude,
      longitude: trip.startLocation.longitude,
    },
    destination: {
      address: trip.endLocation.address,
      latitude: trip.endLocation.latitude,
      longitude: trip.endLocation.longitude,
    },
    cargoDescription: `Trip ${trip.id}`,
    weight: 0,
    volume: 0,
    status: mapTripStatus(trip.status),
    priority: "normal",
    vehicleId: trip.vehicleId,
    vehicleReg: vehicle?.registrationNumber,
    driverId: trip.driverId,
    driverName: driver?.name,
    pickupDueAt: trip.startTime,
    deliveryDueAt:
      trip.endTime || new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
    actualPickupAt: trip.status !== "planned" ? trip.startTime : undefined,
    actualDeliveryAt: trip.endTime,
    eta: trip.endTime,
    currentLocation:
      trip.status === "in-progress"
        ? {
            latitude: trip.startLocation.latitude, // Would be real GPS
            longitude: trip.startLocation.longitude,
            timestamp: new Date().toISOString(),
          }
        : undefined,
    progress,
    exceptions,
    createdAt: trip.createdAt,
    updatedAt: trip.updatedAt,
  };
}

function mapTripStatus(status: Trip["status"]): Shipment["status"] {
  switch (status) {
    case "planned":
      return "assigned";
    case "in-progress":
      return "in_transit";
    case "completed":
      return "delivered";
    case "cancelled":
      return "cancelled";
    default:
      return "pending";
  }
}

function calculateTripProgress(trip: Trip): number {
  if (trip.status === "planned") return 0;
  if (trip.status === "completed") return 100;
  if (trip.status === "in-progress" && trip.startTime && trip.endTime) {
    const start = new Date(trip.startTime).getTime();
    const end = new Date(trip.endTime).getTime();
    const now = Date.now();
    if (now >= end) return 100;
    if (now <= start) return 0;
    return Math.round(((now - start) / (end - start)) * 100);
  }
  return 50; // Default for in-progress without clear times
}

function generateTripExceptions(trip: Trip): ShipmentException[] {
  const exceptions: ShipmentException[] = [];

  // Check for overdue delivery
  if (
    trip.endTime &&
    new Date(trip.endTime) < new Date() &&
    trip.status !== "completed"
  ) {
    exceptions.push({
      id: `exc-${trip.id}-delay`,
      shipmentId: trip.id,
      type: "delay",
      severity: "critical",
      title: "Delivery Overdue",
      description: `Trip was due at ${format(new Date(trip.endTime!), "MMM d, HH:mm")}`,
      detectedAt: new Date().toISOString(),
      detectedBy: "system",
      status: "open",
      relatedTripId: trip.id,
    });
  }

  // Check for excessive duration
  if (trip.status === "in-progress" && trip.startTime) {
    const durationHours =
      (Date.now() - new Date(trip.startTime).getTime()) / (1000 * 60 * 60);
    if (durationHours > 24) {
      // Arbitrary threshold
      exceptions.push({
        id: `exc-${trip.id}-duration`,
        shipmentId: trip.id,
        type: "delay",
        severity: "warning",
        title: "Excessive Trip Duration",
        description: `Trip has been in progress for ${Math.round(durationHours)} hours`,
        detectedAt: new Date().toISOString(),
        detectedBy: "system",
        status: "open",
        relatedTripId: trip.id,
      });
    }
  }

  return exceptions;
}

export function transformTripsToShipments(
  trips: Trip[],
  vehicles: Vehicle[],
  drivers: Driver[],
): Shipment[] {
  const vehicleMap = new Map(vehicles.map((v) => [v.id, v]));
  const driverMap = new Map(drivers.map((d) => [d.id, d]));

  return trips
    .filter((t) => t.status !== "cancelled")
    .map((trip) =>
      transformTripToShipment(
        trip,
        vehicleMap.get(trip.vehicleId),
        driverMap.get(trip.driverId),
      ),
    );
}

// ============================================
// EXCEPTION DETECTION ENGINE
// ============================================

export interface DetectionRule {
  id: string;
  name: string;
  description: string;
  check: (data: DetectionContext) => ShipmentException[];
  enabled: boolean;
  severity: ExceptionSeverity;
  type: ExceptionType;
}

export interface DetectionContext {
  vehicles: VehicleLocation[];
  shipments: Shipment[];
  trips: Trip[];
  drivers: Driver[];
  currentTime: Date;
}

export const defaultDetectionRules: DetectionRule[] = [
  {
    id: "vehicle-offline",
    name: "Vehicle Offline Detection",
    description: "Detect vehicles that haven't sent GPS updates in 15+ minutes",
    severity: "critical",
    type: "delay",
    enabled: true,
    check: (context) => {
      const exceptions: ShipmentException[] = [];
      const threshold = 15 * 60 * 1000; // 15 minutes

      context.vehicles.forEach((vehicle) => {
        const lastUpdate = new Date(vehicle.lastUpdate).getTime();
        if (
          context.currentTime.getTime() - lastUpdate > threshold &&
          vehicle.status !== "offline"
        ) {
          exceptions.push({
            id: `exc-offline-${vehicle.vehicleId}-${Date.now()}`,
            shipmentId: vehicle.currentTripId || "",
            type: "delay",
            severity: "critical",
            title: "Vehicle Offline",
            description: `Vehicle ${vehicle.registrationNumber} has not sent GPS updates for ${Math.round((context.currentTime.getTime() - lastUpdate) / 60000)} minutes`,
            detectedAt: context.currentTime.toISOString(),
            detectedBy: "system",
            status: "open",
            relatedVehicleId: vehicle.vehicleId,
            relatedTripId: vehicle.currentTripId,
          });
        }
      });
      return exceptions;
    },
  },
  {
    id: "shipment-delayed",
    name: "Shipment Delay Detection",
    description: "Detect shipments past their due delivery time",
    severity: "critical",
    type: "delay",
    enabled: true,
    check: (context) => {
      const exceptions: ShipmentException[] = [];

      context.shipments.forEach((shipment) => {
        if (
          shipment.deliveryDueAt &&
          new Date(shipment.deliveryDueAt) < context.currentTime &&
          !["delivered", "cancelled"].includes(shipment.status)
        ) {
          const delayMinutes = Math.round(
            (context.currentTime.getTime() -
              new Date(shipment.deliveryDueAt).getTime()) /
              60000,
          );
          exceptions.push({
            id: `exc-delay-${shipment.id}-${Date.now()}`,
            shipmentId: shipment.id,
            type: "delay",
            severity: delayMinutes > 120 ? "critical" : "warning",
            title: "Delivery Delayed",
            description: `Shipment ${shipment.shipmentNumber} is ${delayMinutes} minutes past due delivery time`,
            detectedAt: context.currentTime.toISOString(),
            detectedBy: "system",
            status: "open",
            relatedVehicleId: shipment.vehicleId,
            relatedTripId: shipment.id,
          });
        }
      });
      return exceptions;
    },
  },
  {
    id: "excessive-idle",
    name: "Excessive Vehicle Idle",
    description:
      "Detect vehicles idle for more than 2 hours during active trips",
    severity: "warning",
    type: "detention",
    enabled: true,
    check: (context) => {
      const exceptions: ShipmentException[] = [];

      context.vehicles.forEach((vehicle) => {
        if (vehicle.status === "idle" && vehicle.currentTripId) {
          // In real implementation, check idle duration from GPS history
          exceptions.push({
            id: `exc-idle-${vehicle.vehicleId}-${Date.now()}`,
            shipmentId: vehicle.currentTripId,
            type: "detention",
            severity: "warning",
            title: "Excessive Idle Time",
            description: `Vehicle ${vehicle.registrationNumber} has been idle for extended period during trip`,
            detectedAt: context.currentTime.toISOString(),
            detectedBy: "system",
            status: "open",
            relatedVehicleId: vehicle.vehicleId,
            relatedTripId: vehicle.currentTripId,
          });
        }
      });
      return exceptions;
    },
  },
  {
    id: "route-deviation",
    name: "Route Deviation Detection",
    description: "Detect vehicles deviating significantly from planned route",
    severity: "warning",
    type: "route_deviation",
    enabled: true,
    check: (context) => {
      // In real implementation, compare actual GPS path with planned route
      return [];
    },
  },
  {
    id: "geofence-breach",
    name: "Geofence Breach Detection",
    description: "Detect unauthorized entry/exit from geofenced areas",
    severity: "warning",
    type: "geofence_breach",
    enabled: true,
    check: (context) => {
      // In real implementation, check geofence events
      return [];
    },
  },
  {
    id: "driver-hours-violation",
    name: "Driver Hours Violation",
    description: "Detect drivers exceeding legal driving hour limits",
    severity: "critical",
    type: "driver_issue",
    enabled: true,
    check: (context) => {
      // In real implementation, check driver logs
      return [];
    },
  },
];

export function runExceptionDetection(
  context: DetectionContext,
): ShipmentException[] {
  const allExceptions: ShipmentException[] = [];

  for (const rule of defaultDetectionRules) {
    if (!rule.enabled) continue;
    try {
      const exceptions = rule.check(context);
      allExceptions.push(...exceptions);
    } catch (error) {
      console.error(`Error running detection rule ${rule.id}:`, error);
    }
  }

  return allExceptions;
}

// ============================================
// ALERT GENERATION ENGINE
// ============================================

export interface AlertRule {
  id: string;
  name: string;
  description: string;
  check: (data: AlertContext) => Alert[];
  enabled: boolean;
}

export interface AlertContext {
  vehicles: VehicleLocation[];
  shipments: Shipment[];
  exceptions: ShipmentException[];
  currentTime: Date;
}

export const defaultAlertRules: AlertRule[] = [
  {
    id: "critical-exception-alert",
    name: "Critical Exception Alert",
    description: "Generate alert for every critical exception",
    enabled: true,
    check: (context) => {
      return context.exceptions
        .filter((e) => e.severity === "critical" && e.status === "open")
        .map((e) => ({
          id: `alert-exc-${e.id}`,
          type: "shipment_at_risk" as AlertType,
          severity: "critical" as AlertSeverity,
          title: `Critical: ${e.title}`,
          message: e.description,
          source: "shipment" as AlertSource,
          sourceId: e.shipmentId,
          triggeredAt: e.detectedAt,
          isRead: false,
          metadata: { exceptionId: e.id },
        }));
    },
  },
  {
    id: "vehicle-breakdown-alert",
    name: "Vehicle Breakdown Alert",
    description: "Alert when vehicle reports breakdown",
    enabled: true,
    check: (context) => {
      return context.vehicles
        .filter((v) => v.status === "breakdown")
        .map((v) => ({
          id: `alert-breakdown-${v.vehicleId}`,
          type: "breakdown_reported" as AlertType,
          severity: "critical" as AlertSeverity,
          title: "Vehicle Breakdown Reported",
          message: `Vehicle ${v.registrationNumber} has reported a breakdown`,
          source: "vehicle" as AlertSource,
          sourceId: v.vehicleId,
          triggeredAt: new Date().toISOString(),
          isRead: false,
          metadata: { vehicleReg: v.registrationNumber },
        }));
    },
  },
  {
    id: "shipment-delayed-alert",
    name: "Shipment Delayed Alert",
    description: "Alert for delayed shipments",
    enabled: true,
    check: (context) => {
      return context.shipments
        .filter(
          (s) =>
            s.status === "delayed" ||
            (s.deliveryDueAt &&
              new Date(s.deliveryDueAt) < context.currentTime &&
              s.status !== "delivered"),
        )
        .map((s) => ({
          id: `alert-delay-${s.id}`,
          type: "shipment_delayed" as AlertType,
          severity: "high" as AlertSeverity,
          title: "Shipment Delayed",
          message: `Shipment ${s.shipmentNumber} is delayed`,
          source: "shipment" as AlertSource,
          sourceId: s.id,
          triggeredAt: new Date().toISOString(),
          isRead: false,
          metadata: { shipmentNumber: s.shipmentNumber },
        }));
    },
  },
  {
    id: "vehicle-offline-alert",
    name: "Vehicle Offline Alert",
    description: "Alert when vehicle goes offline",
    enabled: true,
    check: (context) => {
      const threshold = 15 * 60 * 1000;
      return context.vehicles
        .filter(
          (v) =>
            v.status === "offline" ||
            context.currentTime.getTime() - new Date(v.lastUpdate).getTime() >
              threshold,
        )
        .map((v) => ({
          id: `alert-offline-${v.vehicleId}`,
          type: "vehicle_offline" as AlertType,
          severity: "high" as AlertSeverity,
          title: "Vehicle Offline",
          message: `Vehicle ${v.registrationNumber} is offline or not transmitting`,
          source: "vehicle" as AlertSource,
          sourceId: v.vehicleId,
          triggeredAt: new Date().toISOString(),
          isRead: false,
          metadata: {
            vehicleReg: v.registrationNumber,
            lastUpdate: v.lastUpdate,
          },
        }));
    },
  },
];

export function generateAlerts(context: AlertContext): Alert[] {
  const allAlerts: Alert[] = [];

  for (const rule of defaultAlertRules) {
    if (!rule.enabled) continue;
    try {
      const alerts = rule.check(context);
      allAlerts.push(...alerts);
    } catch (error) {
      console.error(`Error running alert rule ${rule.id}:`, error);
    }
  }

  return allAlerts;
}

// ============================================
// DETENTION CALCULATION
// ============================================

export function calculateDetentionEvents(
  vehicleLocations: VehicleLocation[],
  geofences: Array<{ id: string; name: string; geometry: any; type: string }>,
  freeMinutesMap: Record<string, number> = {},
): DetentionEvent[] {
  // In real implementation, this would:
  // 1. Track vehicle entry/exit from warehouse/customer geofences
  // 2. Calculate dwell time
  // 3. Compare with free time allowance
  // 4. Generate detention events

  // Placeholder implementation
  return [];
}

// ============================================
// ROUTE DEVIATION DETECTION
// ============================================

export function detectRouteDeviations(
  vehicleLocations: VehicleLocation[],
  plannedRoutes: Record<string, Array<{ lat: number; lng: number }>>,
  thresholdMeters: number = 500,
): RouteDeviation[] {
  // In real implementation, this would:
  // 1. Get planned route for each active trip
  // 2. Compare actual GPS positions with planned route
  // 3. Calculate deviation distance
  // 4. Flag significant deviations

  // Placeholder implementation
  return [];
}

// ============================================
// MAIN INTEGRATION FUNCTION
// ============================================

export async function syncFleetDataToControlTower(): Promise<{
  vehicleLocations: VehicleLocation[];
  shipments: Shipment[];
  exceptions: ShipmentException[];
  alerts: Alert[];
}> {
  // Fetch data from existing fleet module
  const [vehiclesResponse, tripsResponse] = await Promise.all([
    fleetService.getVehicles({ limit: 500 }),
    // Would need to add trips service
    Promise.resolve({ data: [], total: 0 }),
  ]);

  const vehicles = vehiclesResponse.data;
  const trips = tripsResponse.data as Trip[];

  // Transform to Control Tower types
  const vehicleLocations = transformVehiclesToLocations(vehicles, trips);
  const shipments = transformTripsToShipments(trips, vehicles, []);

  // Run detection engines
  const detectionContext = {
    vehicles: vehicleLocations,
    shipments,
    trips,
    drivers: [],
    currentTime: new Date(),
  };

  const exceptions = runExceptionDetection(detectionContext);

  const alertContext = {
    vehicles: vehicleLocations,
    shipments,
    exceptions,
    currentTime: new Date(),
  };

  const alerts = generateAlerts(alertContext);

  return {
    vehicleLocations,
    shipments,
    exceptions,
    alerts,
  };
}
