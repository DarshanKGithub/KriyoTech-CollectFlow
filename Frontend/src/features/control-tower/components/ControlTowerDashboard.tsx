"use client";

import { useState } from "react";
import {
  useControlTowerDashboard,
  useControlTowerKPIs,
  useVehicleLocations,
  useExceptions,
  useAlerts,
  useActions,
  useActiveDetentionEvents,
  useActiveRouteDeviations,
  usePredictions,
} from "@/features/control-tower/hooks";
import {
  VehicleLocation,
  Shipment,
  ShipmentException,
  Alert,
  ActionItem,
  DetentionEvent,
  RouteDeviation,
  Prediction,
  ControlTowerKPIs,
  ControlTowerFilters,
} from "../types";
import {
  Truck,
  AlertTriangle,
  Bell,
  CheckCircle,
  Clock,
  MapPin,
  TrendingUp,
  TrendingDown,
  RefreshCw,
  Filter,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Loader2,
  AlertCircle,
  Info,
  MapPin as MapPinIcon,
  Activity,
  Shield,
  Zap,
} from "lucide-react";
import { format, formatDistanceToNow } from "date-fns";

// ============================================
// UTILITY COMPONENTS
// ============================================

function StatusBadge({
  status,
  type,
}: {
  status: string;
  type: "vehicle" | "exception" | "alert" | "action" | "shipment";
}) {
  const vehicleConfigs: Record<
    string,
    { bg: string; text: string; icon: React.ReactNode }
  > = {
    in_transit: {
      bg: "bg-blue-100",
      text: "text-blue-800",
      icon: <Truck className="w-3 h-3" />,
    },
    available: {
      bg: "bg-green-100",
      text: "text-green-800",
      icon: <CheckCircle className="w-3 h-3" />,
    },
    loading: {
      bg: "bg-yellow-100",
      text: "text-yellow-800",
      icon: <Clock className="w-3 h-3" />,
    },
    unloading: {
      bg: "bg-yellow-100",
      text: "text-yellow-800",
      icon: <Clock className="w-3 h-3" />,
    },
    breakdown: {
      bg: "bg-red-100",
      text: "text-red-800",
      icon: <AlertTriangle className="w-3 h-3" />,
    },
    maintenance: {
      bg: "bg-purple-100",
      text: "text-purple-800",
      icon: <Shield className="w-3 h-3" />,
    },
    idle: {
      bg: "bg-gray-100",
      text: "text-gray-800",
      icon: <Activity className="w-3 h-3" />,
    },
    offline: {
      bg: "bg-gray-100",
      text: "text-gray-500",
      icon: <Zap className="w-3 h-3" />,
    },
  };

  const exceptionConfigs: Record<
    string,
    { bg: string; text: string; icon: React.ReactNode }
  > = {
    open: {
      bg: "bg-red-100",
      text: "text-red-800",
      icon: <AlertCircle className="w-3 h-3" />,
    },
    acknowledged: {
      bg: "bg-yellow-100",
      text: "text-yellow-800",
      icon: <Clock className="w-3 h-3" />,
    },
    in_progress: {
      bg: "bg-blue-100",
      text: "text-blue-800",
      icon: <Activity className="w-3 h-3" />,
    },
    resolved: {
      bg: "bg-green-100",
      text: "text-green-800",
      icon: <CheckCircle className="w-3 h-3" />,
    },
    escalated: {
      bg: "bg-purple-100",
      text: "text-purple-800",
      icon: <TrendingUp className="w-3 h-3" />,
    },
    closed: {
      bg: "bg-gray-100",
      text: "text-gray-600",
      icon: <CheckCircle className="w-3 h-3" />,
    },
  };

  const alertConfigs: Record<
    string,
    { bg: string; text: string; icon: React.ReactNode }
  > = {
    critical: {
      bg: "bg-red-100",
      text: "text-red-800",
      icon: <AlertTriangle className="w-3 h-3" />,
    },
    high: {
      bg: "bg-orange-100",
      text: "text-orange-800",
      icon: <AlertTriangle className="w-3 h-3" />,
    },
    medium: {
      bg: "bg-yellow-100",
      text: "text-yellow-800",
      icon: <Info className="w-3 h-3" />,
    },
    low: {
      bg: "bg-blue-100",
      text: "text-blue-800",
      icon: <Info className="w-3 h-3" />,
    },
  };

  const actionConfigs: Record<
    string,
    { bg: string; text: string; icon: React.ReactNode }
  > = {
    pending: {
      bg: "bg-gray-100",
      text: "text-gray-800",
      icon: <Clock className="w-3 h-3" />,
    },
    assigned: {
      bg: "bg-blue-100",
      text: "text-blue-800",
      icon: <Activity className="w-3 h-3" />,
    },
    completed: {
      bg: "bg-green-100",
      text: "text-green-800",
      icon: <CheckCircle className="w-3 h-3" />,
    },
    cancelled: {
      bg: "bg-red-100",
      text: "text-red-800",
      icon: <AlertCircle className="w-3 h-3" />,
    },
    overdue: {
      bg: "bg-red-100",
      text: "text-red-800",
      icon: <AlertTriangle className="w-3 h-3" />,
    },
  };

  const shipmentConfigs: Record<
    string,
    { bg: string; text: string; icon: React.ReactNode }
  > = {
    pending: {
      bg: "bg-gray-100",
      text: "text-gray-800",
      icon: <Clock className="w-3 h-3" />,
    },
    assigned: {
      bg: "bg-blue-100",
      text: "text-blue-800",
      icon: <Truck className="w-3 h-3" />,
    },
    picked_up: {
      bg: "bg-yellow-100",
      text: "text-yellow-800",
      icon: <MapPin className="w-3 h-3" />,
    },
    in_transit: {
      bg: "bg-blue-100",
      text: "text-blue-800",
      icon: <Truck className="w-3 h-3" />,
    },
    at_destination: {
      bg: "bg-green-100",
      text: "text-green-800",
      icon: <MapPinIcon className="w-3 h-3" />,
    },
    delivered: {
      bg: "bg-green-100",
      text: "text-green-800",
      icon: <CheckCircle className="w-3 h-3" />,
    },
    delayed: {
      bg: "bg-red-100",
      text: "text-red-800",
      icon: <AlertTriangle className="w-3 h-3" />,
    },
    exception: {
      bg: "bg-purple-100",
      text: "text-purple-800",
      icon: <AlertCircle className="w-3 h-3" />,
    },
    cancelled: {
      bg: "bg-gray-100",
      text: "text-gray-500",
      icon: <AlertCircle className="w-3 h-3" />,
    },
  };

  let configs: Record<
    string,
    { bg: string; text: string; icon: React.ReactNode }
  > = {};
  switch (type) {
    case "vehicle":
      configs = vehicleConfigs;
      break;
    case "exception":
      configs = exceptionConfigs;
      break;
    case "alert":
      configs = alertConfigs;
      break;
    case "action":
      configs = actionConfigs;
      break;
    case "shipment":
      configs = shipmentConfigs;
      break;
  }

  const config = configs[status] || {
    bg: "bg-gray-100",
    text: "text-gray-800",
    icon: <span>{status}</span>,
  };

  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium ${config.bg} ${config.text}`}
    >
      {config.icon}
      {status.replace(/_/g, " ").replace(/\b\w/g, (l) => l.toUpperCase())}
    </span>
  );
}

function SeverityIndicator({
  severity,
}: {
  severity: "critical" | "warning" | "info" | "high" | "medium" | "low";
}) {
  const configs = {
    critical: { bg: "bg-red-500", pulse: true },
    high: { bg: "bg-orange-500", pulse: true },
    warning: { bg: "bg-yellow-500", pulse: false },
    medium: { bg: "bg-yellow-500", pulse: false },
    info: { bg: "bg-blue-500", pulse: false },
    low: { bg: "bg-green-500", pulse: false },
  };
  const config = configs[severity];
  return (
    <span
      className={`w-2 h-2 rounded-full ${config.bg} ${config.pulse ? "animate-pulse" : ""}`}
    />
  );
}

function TimeAgo({ date }: { date: string }) {
  try {
    return formatDistanceToNow(new Date(date), { addSuffix: true });
  } catch {
    return "Unknown";
  }
}

// ============================================
// KPI CARDS
// ============================================

interface KPICardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  trend?: { value: number; label: string };
  icon: React.ReactNode;
  color: "blue" | "green" | "yellow" | "red" | "purple" | "orange";
  loading?: boolean;
}

function KPICard({
  title,
  value,
  subtitle,
  trend,
  icon,
  color,
  loading,
}: KPICardProps) {
  const colorClasses = {
    blue: "bg-blue-50 border-blue-200 text-blue-800",
    green: "bg-green-50 border-green-200 text-green-800",
    yellow: "bg-yellow-50 border-yellow-200 text-yellow-800",
    red: "bg-red-50 border-red-200 text-red-800",
    purple: "bg-purple-50 border-purple-200 text-purple-800",
    orange: "bg-orange-50 border-orange-200 text-orange-800",
  };

  if (loading) {
    return (
      <div className="p-4 border rounded-lg animate-pulse">
        <div className="h-4 bg-gray-200 rounded w-3/4 mb-2" />
        <div className="h-8 bg-gray-200 rounded w-1/2" />
        <div className="h-3 bg-gray-200 rounded w-1/4 mt-2" />
      </div>
    );
  }

  return (
    <div className={`p-4 border rounded-lg ${colorClasses[color]}`}>
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm font-medium opacity-80">{title}</p>
          <p className="text-2xl font-bold mt-1">{value}</p>
          {subtitle && <p className="text-xs opacity-70 mt-1">{subtitle}</p>}
        </div>
        <div className="p-2 bg-white/50 rounded-lg">{icon}</div>
      </div>
      {trend && (
        <div className="flex items-center gap-1 mt-3 text-xs">
          <TrendingUp className="w-3 h-3 text-green-600" />
          <span className="text-green-600 font-medium">{trend.value}%</span>
          <span className="opacity-70">{trend.label}</span>
        </div>
      )}
    </div>
  );
}

// ============================================
// VEHICLE LIST COMPONENT
// ============================================

function VehicleList({
  vehicles,
  title,
  maxItems = 5,
}: {
  vehicles: VehicleLocation[];
  title: string;
  maxItems?: number;
}) {
  const displayVehicles = vehicles.slice(0, maxItems);

  return (
    <div className="space-y-2">
      <h3 className="font-medium text-sm text-gray-700">
        {title} ({vehicles.length})
      </h3>
      {displayVehicles.length === 0 ? (
        <p className="text-sm text-gray-500 text-center py-4">No vehicles</p>
      ) : (
        <div className="space-y-1">
          {displayVehicles.map((vehicle) => (
            <div
              key={vehicle.vehicleId}
              className="flex items-center justify-between p-2 bg-gray-50 rounded-lg"
            >
              <div className="flex items-center gap-2">
                <Truck className="w-4 h-4 text-gray-500" />
                <div>
                  <p className="text-sm font-medium">
                    {vehicle.registrationNumber}
                  </p>
                  <p className="text-xs text-gray-500">{vehicle.vehicleType}</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={vehicle.status} type="vehicle" />
                {vehicle.driverName && (
                  <span className="text-xs text-gray-500">
                    {vehicle.driverName}
                  </span>
                )}
              </div>
            </div>
          ))}
          {vehicles.length > maxItems && (
            <p className="text-xs text-gray-500 text-center mt-1">
              +{vehicles.length - maxItems} more
            </p>
          )}
        </div>
      )}
    </div>
  );
}

// ============================================
// EXCEPTION LIST COMPONENT
// ============================================

function ExceptionList({
  exceptions,
  title,
  maxItems = 5,
}: {
  exceptions: ShipmentException[];
  title: string;
  maxItems?: number;
}) {
  const displayExceptions = exceptions.slice(0, maxItems);

  return (
    <div className="space-y-2">
      <h3 className="font-medium text-sm text-gray-700">
        {title} ({exceptions.length})
      </h3>
      {displayExceptions.length === 0 ? (
        <p className="text-sm text-gray-500 text-center py-4">No exceptions</p>
      ) : (
        <div className="space-y-1">
          {displayExceptions.map((exception) => (
            <div
              key={exception.id}
              className="flex items-start justify-between p-2 bg-gray-50 rounded-lg border-l-4 border-red-500"
            >
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <SeverityIndicator severity={exception.severity} />
                  <p className="text-sm font-medium truncate">
                    {exception.title}
                  </p>
                </div>
                <p className="text-xs text-gray-500 mt-1 truncate">
                  {exception.description}
                </p>
                <div className="flex items-center gap-2 mt-1">
                  <StatusBadge status={exception.status} type="exception" />
                  <TimeAgo date={exception.detectedAt} />
                </div>
              </div>
            </div>
          ))}
          {exceptions.length > maxItems && (
            <p className="text-xs text-gray-500 text-center mt-1">
              +{exceptions.length - maxItems} more
            </p>
          )}
        </div>
      )}
    </div>
  );
}

// ============================================
// ALERT LIST COMPONENT
// ============================================

function AlertList({
  alerts,
  title,
  maxItems = 5,
}: {
  alerts: Alert[];
  title: string;
  maxItems?: number;
}) {
  const displayAlerts = alerts.slice(0, maxItems);

  return (
    <div className="space-y-2">
      <h3 className="font-medium text-sm text-gray-700">
        {title} ({alerts.length})
      </h3>
      {displayAlerts.length === 0 ? (
        <p className="text-sm text-gray-500 text-center py-4">No alerts</p>
      ) : (
        <div className="space-y-1">
          {displayAlerts.map((alert) => (
            <div
              key={alert.id}
              className="flex items-start justify-between p-2 bg-gray-50 rounded-lg"
            >
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <SeverityIndicator severity={alert.severity} />
                  <p className="text-sm font-medium truncate">{alert.title}</p>
                  {!alert.isRead && (
                    <span className="w-1.5 h-1.5 bg-blue-500 rounded-full" />
                  )}
                </div>
                <p className="text-xs text-gray-500 mt-1 truncate">
                  {alert.message}
                </p>
                <TimeAgo date={alert.triggeredAt} />
              </div>
            </div>
          ))}
          {alerts.length > maxItems && (
            <p className="text-xs text-gray-500 text-center mt-1">
              +{alerts.length - maxItems} more
            </p>
          )}
        </div>
      )}
    </div>
  );
}

// ============================================
// ACTION LIST COMPONENT
// ============================================

function ActionList({
  actions,
  title,
  maxItems = 5,
}: {
  actions: ActionItem[];
  title: string;
  maxItems?: number;
}) {
  const displayActions = actions.slice(0, maxItems);

  return (
    <div className="space-y-2">
      <h3 className="font-medium text-sm text-gray-700">
        {title} ({actions.length})
      </h3>
      {displayActions.length === 0 ? (
        <p className="text-sm text-gray-500 text-center py-4">
          No pending actions
        </p>
      ) : (
        <div className="space-y-1">
          {displayActions.map((action) => (
            <div
              key={action.id}
              className="flex items-start justify-between p-2 bg-gray-50 rounded-lg"
            >
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium truncate">{action.title}</p>
                <p className="text-xs text-gray-500 mt-1 truncate">
                  {action.description}
                </p>
                <div className="flex items-center gap-2 mt-1">
                  <StatusBadge status={action.status} type="action" />
                  <span className="text-xs text-gray-500">
                    Assigned to {action.assignedToName}
                  </span>
                </div>
              </div>
            </div>
          ))}
          {actions.length > maxItems && (
            <p className="text-xs text-gray-500 text-center mt-1">
              +{actions.length - maxItems} more
            </p>
          )}
        </div>
      )}
    </div>
  );
}

// ============================================
// PREDICTION LIST COMPONENT
// ============================================

function PredictionList({
  predictions,
  title,
  maxItems = 3,
}: {
  predictions: Prediction[];
  title: string;
  maxItems?: number;
}) {
  const displayPredictions = predictions.slice(0, maxItems);

  return (
    <div className="space-y-2">
      <h3 className="font-medium text-sm text-gray-700">
        {title} ({predictions.length})
      </h3>
      {displayPredictions.length === 0 ? (
        <p className="text-sm text-gray-500 text-center py-4">No predictions</p>
      ) : (
        <div className="space-y-1">
          {displayPredictions.map((prediction) => (
            <div
              key={prediction.id}
              className="flex items-start justify-between p-2 bg-gray-50 rounded-lg border-l-4 border-purple-500"
            >
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <Zap className="w-4 h-4 text-purple-600" />
                  <p className="text-sm font-medium truncate">
                    {prediction.prediction}
                  </p>
                </div>
                <div className="flex items-center gap-2 mt-1">
                  <span className="text-xs px-2 py-0.5 bg-purple-100 text-purple-800 rounded-full">
                    {Math.round(prediction.confidence * 100)}% confidence
                  </span>
                  <span className="text-xs text-gray-500">
                    {prediction.type.replace(/_/g, " ")}
                  </span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ============================================
// MAIN DASHBOARD COMPONENT
// ============================================

export function ControlTowerDashboard() {
  const [filters, setFilters] = useState<ControlTowerFilters>({});
  const [autoRefresh, setAutoRefresh] = useState(true);

  const {
    data: dashboardData,
    isLoading: dashboardLoading,
    refetch: refetchDashboard,
  } = useControlTowerDashboard(filters);
  const { data: kpis, isLoading: kpisLoading } = useControlTowerKPIs(filters);
  const { data: vehicleLocations = [], isLoading: vehiclesLoading } =
    useVehicleLocations(filters);
  const { data: exceptions = [], isLoading: exceptionsLoading } =
    useExceptions(filters);
  const { data: alerts = [], isLoading: alertsLoading } = useAlerts({
    ...filters,
    unreadOnly: false,
  });
  const { data: actions = [], isLoading: actionsLoading } = useActions(filters);
  const { data: detentionEvents = [], isLoading: detentionLoading } =
    useActiveDetentionEvents();
  const { data: routeDeviations = [], isLoading: routeDevLoading } =
    useActiveRouteDeviations();
  const { data: predictions = [], isLoading: predictionsLoading } =
    usePredictions(filters);

  const handleRefresh = () => {
    refetchDashboard();
  };

  // Calculate derived metrics
  const inTransitVehicles = vehicleLocations.filter(
    (v: VehicleLocation) => v.status === "in_transit",
  );
  const availableVehicles = vehicleLocations.filter(
    (v: VehicleLocation) => v.status === "available",
  );
  const breakdownVehicles = vehicleLocations.filter(
    (v: VehicleLocation) => v.status === "breakdown",
  );
  const maintenanceVehicles = vehicleLocations.filter(
    (v: VehicleLocation) => v.status === "maintenance",
  );
  const criticalExceptions = exceptions.filter(
    (e: ShipmentException) => e.severity === "critical",
  );
  const criticalAlerts = alerts.filter((a: Alert) => a.severity === "critical");
  const pendingActions = actions.filter(
    (a: ActionItem) => a.status === "pending" || a.status === "assigned",
  );

  if (dashboardLoading && kpisLoading) {
    return (
      <div className="p-6 space-y-6 animate-pulse">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-24 bg-gray-100 rounded-lg" />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {[1, 2].map((i) => (
            <div key={i} className="h-64 bg-gray-100 rounded-lg" />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-64 bg-gray-100 rounded-lg" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Control Tower</h1>
          <p className="text-sm text-gray-500 mt-1">
            Real-time logistics operations command center
          </p>
        </div>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="rounded border-gray-300"
            />
            Auto-refresh (30s)
          </label>
          <button
            onClick={handleRefresh}
            disabled={dashboardLoading}
            className="px-3 py-1.5 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 flex items-center gap-2"
          >
            <RefreshCw className="w-4 h-4" />
            Refresh
          </button>
        </div>
      </div>

      {/* KPI Cards Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KPICard
          title="Total Vehicles"
          value={
            kpis?.fleet.totalVehicles ??
            dashboardData?.kpis.fleet.totalVehicles ??
            0
          }
          subtitle={`${inTransitVehicles.length} in transit • ${availableVehicles.length} available`}
          icon={<Truck className="w-6 h-6" />}
          color="blue"
          loading={kpisLoading}
        />
        <KPICard
          title="Active Shipments"
          value={
            kpis?.shipments.totalActive ??
            dashboardData?.kpis.shipments.totalActive ??
            0
          }
          subtitle={`${kpis?.shipments.onTime ?? dashboardData?.kpis.shipments.onTime ?? 0} on time • ${kpis?.shipments.delayed ?? dashboardData?.kpis.shipments.delayed ?? 0} delayed`}
          icon={<MapPin className="w-6 h-6" />}
          color="green"
          loading={kpisLoading}
        />
        <KPICard
          title="Open Exceptions"
          value={
            kpis?.exceptions.totalOpen ??
            dashboardData?.kpis.exceptions.totalOpen ??
            0
          }
          subtitle={`${criticalExceptions.length} critical • ${exceptions.filter((e: ShipmentException) => e.severity === "warning").length} warnings`}
          icon={<AlertTriangle className="w-6 h-6" />}
          color="red"
          loading={kpisLoading}
        />
        <KPICard
          title="On-Time Delivery"
          value={`${(kpis?.shipments.onTimeDeliveryRate ?? dashboardData?.kpis.shipments.onTimeDeliveryRate ?? 0).toFixed(1)}%`}
          subtitle={`${kpis?.performance.onTimePerformance ?? dashboardData?.kpis.performance.onTimePerformance ?? 0}% fleet utilization`}
          icon={<TrendingUp className="w-6 h-6" />}
          color="purple"
          loading={kpisLoading}
        />
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Left Column - Fleet Overview */}
        <div className="lg:col-span-2 space-y-4">
          {/* Live Fleet Map Placeholder */}
          <div className="bg-white border rounded-lg p-4 h-80">
            <div className="flex items-center justify-between mb-4">
              <h2 className="font-semibold text-gray-900">Live Fleet Map</h2>
              <span className="text-xs text-gray-500">
                Last updated: {format(new Date(), "HH:mm:ss")}
              </span>
            </div>
            <div className="h-full bg-gray-50 rounded-lg flex items-center justify-center">
              <div className="text-center text-gray-500">
                <MapPinIcon className="w-12 h-12 mx-auto mb-2 opacity-30" />
                <p>Map integration placeholder</p>
                <p className="text-xs">Integrate with Mapbox/Google Maps</p>
              </div>
            </div>
          </div>

          {/* Fleet Status Breakdown */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <VehicleList
              vehicles={inTransitVehicles}
              title="In Transit"
              maxItems={3}
            />
            <VehicleList
              vehicles={availableVehicles}
              title="Available"
              maxItems={3}
            />
            <VehicleList
              vehicles={breakdownVehicles}
              title="Breakdowns"
              maxItems={3}
            />
            <VehicleList
              vehicles={maintenanceVehicles}
              title="Maintenance"
              maxItems={3}
            />
          </div>
        </div>

        {/* Right Column - Exceptions & Alerts */}
        <div className="space-y-4">
          {/* Critical Exceptions */}
          <div className="bg-white border rounded-lg p-4">
            <ExceptionList
              exceptions={criticalExceptions}
              title="Critical Exceptions"
              maxItems={5}
            />
          </div>

          {/* Active Alerts */}
          <div className="bg-white border rounded-lg p-4">
            <AlertList
              alerts={criticalAlerts}
              title="Critical Alerts"
              maxItems={5}
            />
          </div>

          {/* Pending Actions */}
          <div className="bg-white border rounded-lg p-4">
            <ActionList
              actions={pendingActions}
              title="Pending Actions"
              maxItems={5}
            />
          </div>
        </div>
      </div>

      {/* Second Row - Shipments, Detention, Route Deviations, Predictions */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        {/* Active Shipments */}
        <div className="lg:col-span-2 bg-white border rounded-lg p-4">
          <h2 className="font-semibold text-gray-900 mb-4">
            Active Shipments at Risk
          </h2>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {dashboardData?.activeShipments
              ?.filter(
                (s: Shipment) =>
                  s.status === "delayed" ||
                  s.status === "at_risk" ||
                  s.status === "exception",
              )
              .slice(0, 10)
              .map((shipment: Shipment) => (
                <div
                  key={shipment.id}
                  className="p-3 bg-gray-50 rounded-lg border-l-4 border-orange-500"
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="font-medium text-sm">
                        {shipment.shipmentNumber}
                      </p>
                      <p className="text-xs text-gray-500">
                        {shipment.origin.address} →{" "}
                        {shipment.destination.address}
                      </p>
                    </div>
                    <StatusBadge status={shipment.status} type="shipment" />
                  </div>
                  <div className="flex items-center gap-4 mt-2 text-xs text-gray-500">
                    <span>
                      Due:{" "}
                      {format(new Date(shipment.deliveryDueAt), "MMM d, HH:mm")}
                    </span>
                    <span>Progress: {shipment.progress}%</span>
                    {shipment.vehicleReg && (
                      <span>Vehicle: {shipment.vehicleReg}</span>
                    )}
                  </div>
                  {shipment.exceptions.length > 0 && (
                    <div className="mt-2 flex gap-1 flex-wrap">
                      {shipment.exceptions.slice(0, 2).map((ex) => (
                        <StatusBadge
                          key={ex.id}
                          status={ex.severity}
                          type="exception"
                        />
                      ))}
                    </div>
                  )}
                </div>
              )) || (
              <p className="text-gray-500 text-center py-8">
                No at-risk shipments
              </p>
            )}
          </div>
        </div>

        {/* Detention Events */}
        <div className="bg-white border rounded-lg p-4">
          <h2 className="font-semibold text-gray-900 mb-4">
            Active Detention Events
          </h2>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {detentionEvents.length > 0 ? (
              detentionEvents.slice(0, 10).map((event: DetentionEvent) => (
                <div key={event.id} className="p-3 bg-gray-50 rounded-lg">
                  <div className="flex items-center justify-between">
                    <p className="font-medium text-sm">{event.vehicleReg}</p>
                    <span className="text-xs px-2 py-0.5 bg-yellow-100 text-yellow-800 rounded-full">
                      {event.durationMinutes} min
                    </span>
                  </div>
                  <p className="text-xs text-gray-500 mt-1">
                    {event.locationName}
                  </p>
                  <div className="flex items-center gap-2 mt-1 text-xs text-gray-500">
                    <span>Free: {event.allowedFreeMinutes} min</span>
                    <span>Chargeable: {event.chargeableMinutes} min</span>
                    {event.estimatedCharge && (
                      <span className="text-red-600 font-medium">
                        ₹{event.estimatedCharge.toLocaleString()}
                      </span>
                    )}
                  </div>
                </div>
              ))
            ) : (
              <p className="text-gray-500 text-center py-8">
                No active detention
              </p>
            )}
          </div>
        </div>

        {/* Route Deviations */}
        <div className="bg-white border rounded-lg p-4">
          <h2 className="font-semibold text-gray-900 mb-4">Route Deviations</h2>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {routeDeviations.length > 0 ? (
              routeDeviations.slice(0, 10).map((dev: RouteDeviation) => (
                <div
                  key={dev.id}
                  className="p-3 bg-gray-50 rounded-lg border-l-4 border-red-500"
                >
                  <p className="font-medium text-sm">{dev.vehicleReg}</p>
                  <p className="text-xs text-gray-500 mt-1">
                    {dev.deviationDistance}m deviation
                  </p>
                  <div className="flex items-center gap-2 mt-2">
                    <StatusBadge status={dev.deviationType} type="exception" />
                    <TimeAgo date={dev.detectedAt} />
                  </div>
                </div>
              ))
            ) : (
              <p className="text-gray-500 text-center py-8">
                No route deviations
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Third Row - Predictions & Analytics */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Predictions */}
        <div className="bg-white border rounded-lg p-4">
          <PredictionList
            predictions={predictions}
            title="AI Predictions"
            maxItems={5}
          />
        </div>

        {/* Exception Summary by Type */}
        <div className="bg-white border rounded-lg p-4">
          <h2 className="font-semibold text-gray-900 mb-4">
            Exceptions by Type
          </h2>
          <div className="space-y-2">
            {Object.entries(kpis?.exceptions.byType || {}).map(
              ([type, count]: [string, number]) => (
                <div
                  key={type}
                  className="flex items-center justify-between p-2 bg-gray-50 rounded"
                >
                  <span className="text-sm capitalize">
                    {type.replace(/_/g, " ")}
                  </span>
                  <span className="font-medium text-gray-900">{count}</span>
                </div>
              ),
            )}
          </div>
        </div>

        {/* Performance Metrics */}
        <div className="bg-white border rounded-lg p-4">
          <h2 className="font-semibold text-gray-900 mb-4">
            Performance Metrics
          </h2>
          <div className="space-y-3">
            <div>
              <div className="flex justify-between text-sm mb-1">
                <span>Fleet Utilization</span>
                <span className="font-medium">
                  {kpis?.performance.fleetUtilization ??
                    dashboardData?.kpis.performance.fleetUtilization ??
                    0}
                  %
                </span>
              </div>
              <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
                <div
                  className="h-full bg-blue-500 rounded-full transition-all"
                  style={{
                    width: `${kpis?.performance.fleetUtilization ?? dashboardData?.kpis.performance.fleetUtilization ?? 0}%`,
                  }}
                />
              </div>
            </div>
            <div>
              <div className="flex justify-between text-sm mb-1">
                <span>Driver Utilization</span>
                <span className="font-medium">
                  {kpis?.performance.driverUtilization ??
                    dashboardData?.kpis.performance.driverUtilization ??
                    0}
                  %
                </span>
              </div>
              <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
                <div
                  className="h-full bg-green-500 rounded-full transition-all"
                  style={{
                    width: `${kpis?.performance.driverUtilization ?? dashboardData?.kpis.performance.driverUtilization ?? 0}%`,
                  }}
                />
              </div>
            </div>
            <div>
              <div className="flex justify-between text-sm mb-1">
                <span>Exception Rate</span>
                <span className="font-medium">
                  {kpis?.performance.exceptionRate ??
                    dashboardData?.kpis.performance.exceptionRate ??
                    0}
                  /100 trips
                </span>
              </div>
              <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
                <div
                  className="h-full bg-red-500 rounded-full transition-all"
                  style={{
                    width: `${Math.min((kpis?.performance.exceptionRate ?? dashboardData?.kpis.performance.exceptionRate ?? 0) * 10, 100)}%`,
                  }}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3 pt-2">
              <div className="text-center p-2 bg-gray-50 rounded">
                <p className="text-2xl font-bold text-gray-900">
                  ₹
                  {(
                    kpis?.financial.revenueToday ??
                    dashboardData?.kpis.financial.revenueToday ??
                    0
                  ).toLocaleString()}
                </p>
                <p className="text-xs text-gray-500">Revenue Today</p>
              </div>
              <div className="text-center p-2 bg-gray-50 rounded">
                <p className="text-2xl font-bold text-gray-900">
                  ₹
                  {(
                    kpis?.financial.fuelCostToday ??
                    dashboardData?.kpis.financial.fuelCostToday ??
                    0
                  ).toLocaleString()}
                </p>
                <p className="text-xs text-gray-500">Fuel Cost Today</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
