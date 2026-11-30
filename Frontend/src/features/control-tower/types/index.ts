// Control Tower Types
// Centralized types for Logistics Control Tower module

// ============================================
// CORE ENTITIES
// ============================================

export interface GPSLocation {
  latitude: number;
  longitude: number;
  accuracy?: number;
  speed?: number; // km/h
  heading?: number; // degrees
  altitude?: number;
  timestamp: string;
}

export interface VehicleLocation extends GPSLocation {
  vehicleId: string;
  registrationNumber: string;
  vehicleType: string;
  driverId?: string;
  driverName?: string;
  status: VehicleStatus;
  fuelLevel?: number; // percentage
  temperature?: number; // for cold chain
  lastUpdate: string;
  isMoving: boolean;
  currentTripId?: string;
}

export type VehicleStatus = 
  | 'in_transit'
  | 'available'
  | 'loading'
  | 'unloading'
  | 'breakdown'
  | 'maintenance'
  | 'idle'
  | 'offline';

export interface Shipment {
  id: string;
  shipmentNumber: string;
  origin: LocationPoint;
  destination: LocationPoint;
  cargoDescription: string;
  weight: number; // kg
  volume: number; // cubic meters
  status: ShipmentStatus;
  priority: 'low' | 'normal' | 'high' | 'critical';
  vehicleId?: string;
  vehicleReg?: string;
  driverId?: string;
  driverName?: string;
  pickupDueAt: string;
  deliveryDueAt: string;
  actualPickupAt?: string;
  actualDeliveryAt?: string;
  eta?: string; // predicted ETA
  currentLocation?: GPSLocation;
  progress: number; // 0-100
  exceptions: ShipmentException[];
  createdAt: string;
  updatedAt: string;
}

export interface LocationPoint {
  address: string;
  latitude: number;
  longitude: number;
  geofenceId?: string;
}

export type ShipmentStatus = 
  | 'pending'
  | 'assigned'
  | 'picked_up'
  | 'in_transit'
  | 'at_destination'
  | 'delivered'
  | 'delayed'
  | 'at_risk'
  | 'exception'
  | 'cancelled';

// ============================================
// EXCEPTION MANAGEMENT
// ============================================

export interface ShipmentException {
  id: string;
  shipmentId: string;
  type: ExceptionType;
  severity: ExceptionSeverity;
  title: string;
  description: string;
  detectedAt: string;
  detectedBy: 'system' | 'driver' | 'dispatcher' | 'customer' | 'manual';
  status: ExceptionStatus;
  acknowledgedAt?: string;
  acknowledgedBy?: string;
  assignedTo?: string; // user ID
  assignedToName?: string;
  resolvedAt?: string;
  resolvedBy?: string;
  resolution?: string;
  relatedVehicleId?: string;
  relatedTripId?: string;
  metadata?: Record<string, any>;
}

export type ExceptionType = 
  | 'delay'
  | 'breakdown'
  | 'route_deviation'
  | 'geofence_breach'
  | 'detention'
  | 'temperature_excursion'
  | 'driver_issue'
  | 'document_missing'
  | 'customer_unavailable'
  | 'weather'
  | 'traffic'
  | 'other';

export type ExceptionSeverity = 'critical' | 'warning' | 'info';

export type ExceptionStatus = 
  | 'open'
  | 'acknowledged'
  | 'in_progress'
  | 'resolved'
  | 'escalated'
  | 'closed';

// ============================================
// ALERT MANAGEMENT
// ============================================

export interface Alert {
  id: string;
  type: AlertType;
  severity: AlertSeverity;
  title: string;
  message: string;
  source: AlertSource;
  sourceId: string; // vehicleId, shipmentId, driverId, etc.
  triggeredAt: string;
  acknowledgedAt?: string;
  acknowledgedBy?: string;
  resolvedAt?: string;
  resolvedBy?: string;
  isRead: boolean;
  metadata?: Record<string, any>;
  actions?: AlertAction[];
}

export type AlertType = 
  | 'vehicle_offline'
  | 'vehicle_speeding'
  | 'vehicle_idle_excessive'
  | 'geofence_entry'
  | 'geofence_exit'
  | 'shipment_delayed'
  | 'shipment_at_risk'
  | 'delivery_overdue'
  | 'pickup_overdue'
  | 'driver_hours_violation'
  | 'driver_unassigned'
  | 'maintenance_due'
  | 'insurance_expiring'
  | 'permit_expiring'
  | 'fuel_low'
  | 'temperature_out_of_range'
  | 'detention_excessive'
  | 'route_deviation'
  | 'breakdown_reported'
  | 'pod_pending'
  | 'custom';

export type AlertSeverity = 'critical' | 'high' | 'medium' | 'low';

export type AlertSource = 'vehicle' | 'shipment' | 'driver' | 'warehouse' | 'system' | 'external';

export interface AlertAction {
  id: string;
  label: string;
  type: 'navigate' | 'api_call' | 'dismiss' | 'escalate' | 'assign';
  payload?: Record<string, any>;
}

// ============================================
// ACTION MANAGEMENT (Corrective Workflows)
// ============================================

export interface ActionItem {
  id: string;
  title: string;
  description: string;
  type: ActionType;
  priority: ActionPriority;
  status: ActionStatus;
  sourceExceptionId?: string;
  sourceAlertId?: string;
  assignedTo: string;
  assignedToName: string;
  assignedBy: string;
  assignedByName: string;
  createdAt: string;
  dueAt?: string;
  startedAt?: string;
  completedAt?: string;
  completedBy?: string;
  cancelledAt?: string;
  cancellationReason?: string;
  steps: ActionStep[];
  metadata?: Record<string, any>;
}

export type ActionType = 
  | 'dispatch_replacement_vehicle'
  | 'arrange_roadside_assistance'
  | 'contact_driver'
  | 'contact_customer'
  | 'reroute_vehicle'
  | 'reschedule_delivery'
  | 'escalate_to_manager'
  | 'file_insurance_claim'
  | 'schedule_maintenance'
  | 'verify_pod'
  | 'update_eta'
  | 'custom';

export type ActionPriority = 'urgent' | 'high' | 'normal' | 'low';

export type ActionStatus = 
  | 'pending'
  | 'assigned'
  | 'in_progress'
  | 'completed'
  | 'cancelled'
  | 'overdue';

export interface ActionStep {
  id: string;
  actionItemId: string;
  sequence: number;
  title: string;
  description: string;
  type: 'manual' | 'automated' | 'approval' | 'notification';
  status: 'pending' | 'in_progress' | 'completed' | 'skipped' | 'failed';
  assignedTo?: string;
  completedAt?: string;
  completedBy?: string;
  result?: string;
  metadata?: Record<string, any>;
}

// ============================================
// GEOFENCING
// ============================================

export interface Geofence {
  id: string;
  name: string;
  type: GeofenceType;
  geometry: GeofenceGeometry;
  address?: string;
  radius?: number; // for circular geofences (meters)
  metadata?: Record<string, any>;
  isActive: boolean;
  createdAt: string;
  updatedAt: string;
}

export type GeofenceType = 
  | 'warehouse'
  | 'customer_site'
  | 'fuel_station'
  | 'rest_area'
  | 'toll_plaza'
  | 'border_checkpoint'
  | 'service_center'
  | 'custom';

export interface GeofenceGeometry {
  type: 'Point' | 'Polygon' | 'Circle';
  coordinates: number[][] | number[]; // [lng, lat] for Point, [[lng, lat], ...] for Polygon, [lng, lat, radius] for Circle
}

export interface GeofenceEvent {
  id: string;
  geofenceId: string;
  geofenceName: string;
  vehicleId: string;
  vehicleReg: string;
  driverId?: string;
  eventType: 'entry' | 'exit' | 'dwell';
  timestamp: string;
  location: GPSLocation;
  dwellDuration?: number; // seconds, for dwell events
}

// ============================================
// DETENTION MONITORING
// ============================================

export interface DetentionEvent {
  id: string;
  vehicleId: string;
  vehicleReg: string;
  driverId?: string;
  driverName?: string;
  locationId: string;
  locationName: string;
  locationType: 'warehouse' | 'customer_site' | 'port' | 'terminal' | 'other';
  startTime: string;
  endTime?: string;
  durationMinutes: number;
  allowedFreeMinutes: number;
  chargeableMinutes: number;
  detentionRate?: number; // per hour
  estimatedCharge?: number;
  status: 'active' | 'completed' | 'disputed';
  metadata?: Record<string, any>;
}

// ============================================
// ROUTE MONITORING
// ============================================

export interface RouteDeviation {
  id: string;
  tripId: string;
  vehicleId: string;
  vehicleReg: string;
  plannedRoute: RoutePoint[];
  actualRoute: RoutePoint[];
  deviationPoint: RoutePoint;
  deviationDistance: number; // meters
  deviationType: 'minor' | 'major' | 'unauthorized';
  detectedAt: string;
  reason?: string;
  acknowledgedAt?: string;
  acknowledgedBy?: string;
}

export interface RoutePoint {
  latitude: number;
  longitude: number;
  sequence: number;
  address?: string;
  plannedTime?: string;
  actualTime?: string;
}

// ============================================
// KPIs & METRICS
// ============================================

export interface ControlTowerKPIs {
  fleet: FleetKPIs;
  shipments: ShipmentKPIs;
  exceptions: ExceptionKPIs;
  performance: PerformanceKPIs;
  financial: FinancialKPIs;
  lastUpdated: string;
}

export interface FleetKPIs {
  totalVehicles: number;
  inTransit: number;
  available: number;
  loading: number;
  breakdown: number;
  maintenance: number;
  idle: number;
  offline: number;
  utilizationRate: number; // percentage
  averageSpeed: number; // km/h
  totalDistanceToday: number; // km
}

export interface ShipmentKPIs {
  totalActive: number;
  onTime: number;
  delayed: number;
  atRisk: number;
  deliveredToday: number;
  pickupPending: number;
  deliveryPending: number;
  onTimeDeliveryRate: number; // percentage
  averageTransitTime: number; // hours
}

export interface ExceptionKPIs {
  totalOpen: number;
  critical: number;
  warning: number;
  info: number;
  acknowledged: number;
  inProgress: number;
  resolvedToday: number;
  avgResolutionTime: number; // hours
  byType: Record<ExceptionType, number>;
}

export interface PerformanceKPIs {
  fleetUtilization: number;
  driverUtilization: number;
  onTimePerformance: number;
  exceptionRate: number; // exceptions per 100 trips
  fuelEfficiency: number; // km/l
  costPerKm: number;
}

export interface FinancialKPIs {
  revenueToday: number;
  outstandingReceivables: number;
  unbilledTrips: number;
  detentionCharges: number;
  fuelCostToday: number;
  maintenanceCostToday: number;
}

// ============================================
// PREDICTIVE ANALYTICS
// ============================================

export interface Prediction {
  id: string;
  type: PredictionType;
  targetId: string; // vehicleId, shipmentId, driverId
  targetType: 'vehicle' | 'shipment' | 'driver' | 'route';
  prediction: string;
  confidence: number; // 0-1
  predictedAt: string;
  validUntil?: string;
  factors: PredictionFactor[];
  recommendedActions: string[];
  metadata?: Record<string, any>;
}

export type PredictionType = 
  | 'delay_risk'
  | 'breakdown_risk'
  | 'maintenance_due'
  | 'fuel_shortage'
  | 'driver_fatigue'
  | 'route_congestion'
  | 'weather_impact'
  | 'capacity_shortage'
  | 'cost_overrun'
  | 'sla_breach';

export interface PredictionFactor {
  name: string;
  value: string | number;
  impact: 'high' | 'medium' | 'low';
  description: string;
}

// ============================================
// DASHBOARD & UI STATE
// ============================================

export interface ControlTowerDashboardData {
  kpis: ControlTowerKPIs;
  vehicleLocations: VehicleLocation[];
  activeShipments: Shipment[];
  activeExceptions: ShipmentException[];
  activeAlerts: Alert[];
  pendingActions: ActionItem[];
  recentPredictions: Prediction[];
  geofenceEvents: GeofenceEvent[];
  detentionEvents: DetentionEvent[];
  routeDeviations: RouteDeviation[];
}

export interface MapViewport {
  center: { lat: number; lng: number };
  zoom: number;
  bounds?: {
    north: number;
    south: number;
    east: number;
    west: number;
  };
}

export interface ControlTowerFilters {
  dateRange?: { start: string; end: string };
  vehicleIds?: string[];
  driverIds?: string[];
  branchIds?: string[];
  statuses?: VehicleStatus[];
  shipmentStatuses?: ShipmentStatus[];
  exceptionSeverities?: ExceptionSeverity[];
  alertSeverities?: AlertSeverity[];
  exceptionStatuses?: ExceptionStatus[];
  exceptionTypes?: ExceptionType[];
  alertSources?: AlertSource[];
  alertTypes?: AlertType[];
  actionStatuses?: ActionStatus[];
  actionPriorities?: ActionPriority[];
  actionTypes?: ActionType[];
  predictionTypes?: PredictionType[];
  search?: string;
}

// ============================================
// API RESPONSE TYPES
// ============================================

export interface PaginatedResponse<T> {
  data: T[];
  total: number;
  page: number;
  limit: number;
  totalPages: number;
}

export interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: string;
  message?: string;
}
