"use client";

import { useState } from "react";
import {
  useAlerts,
  useAcknowledgeAlert,
  useDismissAlert,
  useMarkAlertAsRead,
  useBulkAcknowledgeAlerts,
} from "@/features/control-tower/hooks";
import type {
  Alert,
  AlertSeverity,
  AlertType,
  AlertSource,
  ControlTowerFilters,
} from "../types";
import {
  Bell,
  BellOff,
  CheckCircle,
  XCircle,
  Filter,
  Search,
  ChevronDown,
  ChevronUp,
  MoreVertical,
  AlertTriangle,
  Info,
  AlertCircle,
  Zap,
  Loader2,
  Shield,
  Eye,
  EyeOff,
} from "lucide-react";
import { format, formatDistanceToNow } from "date-fns";

// ============================================
// CONSTANTS
// ============================================

const ALERT_TYPE_CONFIG: Record<
  AlertType,
  { label: string; icon: React.ReactNode; color: string }
> = {
  vehicle_offline: {
    label: "Vehicle Offline",
    icon: <Zap className="w-4 h-4" />,
    color: "text-red-500",
  },
  vehicle_speeding: {
    label: "Speeding",
    icon: <AlertTriangle className="w-4 h-4" />,
    color: "text-orange-500",
  },
  vehicle_idle_excessive: {
    label: "Excessive Idle",
    icon: <AlertCircle className="w-4 h-4" />,
    color: "text-yellow-500",
  },
  geofence_entry: {
    label: "Geofence Entry",
    icon: <Shield className="w-4 h-4" />,
    color: "text-blue-500",
  },
  geofence_exit: {
    label: "Geofence Exit",
    icon: <Shield className="w-4 h-4" />,
    color: "text-blue-500",
  },
  shipment_delayed: {
    label: "Shipment Delayed",
    icon: <AlertTriangle className="w-4 h-4" />,
    color: "text-red-500",
  },
  shipment_at_risk: {
    label: "Shipment At Risk",
    icon: <AlertCircle className="w-4 h-4" />,
    color: "text-orange-500",
  },
  delivery_overdue: {
    label: "Delivery Overdue",
    icon: <AlertTriangle className="w-4 h-4" />,
    color: "text-red-500",
  },
  pickup_overdue: {
    label: "Pickup Overdue",
    icon: <AlertTriangle className="w-4 h-4" />,
    color: "text-orange-500",
  },
  driver_hours_violation: {
    label: "Hours Violation",
    icon: <AlertCircle className="w-4 h-4" />,
    color: "text-red-500",
  },
  driver_unassigned: {
    label: "Driver Unassigned",
    icon: <Info className="w-4 h-4" />,
    color: "text-yellow-500",
  },
  maintenance_due: {
    label: "Maintenance Due",
    icon: <Shield className="w-4 h-4" />,
    color: "text-purple-500",
  },
  insurance_expiring: {
    label: "Insurance Expiring",
    icon: <AlertCircle className="w-4 h-4" />,
    color: "text-yellow-500",
  },
  permit_expiring: {
    label: "Permit Expiring",
    icon: <AlertCircle className="w-4 h-4" />,
    color: "text-yellow-500",
  },
  fuel_low: {
    label: "Low Fuel",
    icon: <Zap className="w-4 h-4" />,
    color: "text-orange-500",
  },
  temperature_out_of_range: {
    label: "Temp Out of Range",
    icon: <AlertTriangle className="w-4 h-4" />,
    color: "text-red-500",
  },
  detention_excessive: {
    label: "Excessive Detention",
    icon: <AlertCircle className="w-4 h-4" />,
    color: "text-yellow-500",
  },
  route_deviation: {
    label: "Route Deviation",
    icon: <AlertTriangle className="w-4 h-4" />,
    color: "text-red-500",
  },
  breakdown_reported: {
    label: "Breakdown Reported",
    icon: <AlertTriangle className="w-4 h-4" />,
    color: "text-red-500",
  },
  pod_pending: {
    label: "POD Pending",
    icon: <Info className="w-4 h-4" />,
    color: "text-blue-500",
  },
  custom: {
    label: "Custom Alert",
    icon: <Bell className="w-4 h-4" />,
    color: "text-gray-500",
  },
};

const SEVERITY_CONFIG: Record<
  AlertSeverity,
  { label: string; color: string; bg: string; icon: React.ReactNode }
> = {
  critical: {
    label: "Critical",
    color: "text-red-700",
    bg: "bg-red-100",
    icon: <AlertTriangle className="w-3 h-3" />,
  },
  high: {
    label: "High",
    color: "text-orange-700",
    bg: "bg-orange-100",
    icon: <AlertTriangle className="w-3 h-3" />,
  },
  medium: {
    label: "Medium",
    color: "text-yellow-700",
    bg: "bg-yellow-100",
    icon: <AlertCircle className="w-3 h-3" />,
  },
  low: {
    label: "Low",
    color: "text-blue-700",
    bg: "bg-blue-100",
    icon: <Info className="w-3 h-3" />,
  },
};

const SOURCE_CONFIG: Record<string, { label: string; icon: React.ReactNode }> =
  {
    vehicle: { label: "Vehicle", icon: <Zap className="w-3 h-3" /> },
    shipment: { label: "Shipment", icon: <Shield className="w-3 h-3" /> },
    driver: { label: "Driver", icon: <Info className="w-3 h-3" /> },
    warehouse: { label: "Warehouse", icon: <Shield className="w-3 h-3" /> },
    system: { label: "System", icon: <AlertCircle className="w-3 h-3" /> },
    external: { label: "External", icon: <Zap className="w-3 h-3" /> },
  };

// ============================================
// ALERT ROW COMPONENT
// ============================================

interface AlertRowProps {
  alert: Alert;
  onAcknowledge: (id: string) => void;
  onDismiss: (id: string) => void;
  onMarkRead: (id: string) => void;
  onViewDetails: (alert: Alert) => void;
  currentUserId: string;
  selectedIds: string[];
  onSelectionChange: (id: string, checked: boolean) => void;
}

function AlertRow({
  alert,
  onAcknowledge,
  onDismiss,
  onMarkRead,
  onViewDetails,
  currentUserId,
  selectedIds,
  onSelectionChange,
}: AlertRowProps) {
  const [showActions, setShowActions] = useState(false);
  const isSelected = selectedIds.includes(alert.id);
  const acknowledgeMutation = useAcknowledgeAlert();
  const dismissMutation = useDismissAlert();
  const markReadMutation = useMarkAlertAsRead();

  const typeConfig = ALERT_TYPE_CONFIG[alert.type] || {
    label: alert.type,
    icon: <Bell className="w-4 h-4" />,
    color: "text-gray-500",
  };
  const severityConfig = SEVERITY_CONFIG[alert.severity];
  const sourceConfig = SOURCE_CONFIG[alert.source] || {
    label: alert.source,
    icon: <Bell className="w-3 h-3" />,
  };

  const handleAcknowledge = () => {
    acknowledgeMutation.mutate({ id: alert.id, userId: currentUserId });
  };

  const handleDismiss = () => {
    dismissMutation.mutate({ id: alert.id, userId: currentUserId });
  };

  const handleMarkRead = () => {
    markReadMutation.mutate(alert.id);
  };

  return (
    <tr
      className={`hover:bg-gray-50 transition-colors ${!alert.isRead ? "bg-blue-25" : ""}`}
    >
      <td className="px-4 py-3">
        <input
          type="checkbox"
          checked={isSelected}
          onChange={(e) => onSelectionChange(alert.id, e.target.checked)}
          className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
        />
      </td>
      <td className="px-4 py-3">
        <div className="flex items-center gap-2">
          <span className={typeConfig.color}>{typeConfig.icon}</span>
          <span className="text-sm font-medium">{typeConfig.label}</span>
        </div>
      </td>
      <td className="px-4 py-3">
        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${severityConfig.bg} ${severityConfig.color}`}
          >
            {severityConfig.icon}
            {severityConfig.label}
          </span>
          {!alert.isRead && (
            <span
              className="w-1.5 h-1.5 bg-blue-500 rounded-full"
              title="Unread"
            />
          )}
        </div>
      </td>
      <td className="px-4 py-3">
        <p className="font-medium text-gray-900 truncate max-w-xs">
          {alert.title}
        </p>
        <p className="text-xs text-gray-500 truncate max-w-xs">
          {alert.message}
        </p>
      </td>
      <td className="px-4 py-3 text-sm text-gray-500">
        <div className="flex items-center gap-1">
          {sourceConfig.icon}
          {sourceConfig.label}
          {alert.sourceId && (
            <span className="font-mono text-xs">
              ({alert.sourceId.slice(0, 8)})
            </span>
          )}
        </div>
      </td>
      <td className="px-4 py-3 text-xs text-gray-500 whitespace-nowrap">
        {formatDistanceToNow(new Date(alert.triggeredAt), { addSuffix: true })}
      </td>
      <td className="px-4 py-3">
        <div className="flex items-center justify-end gap-1">
          {!alert.acknowledgedAt && (
            <button
              onClick={handleAcknowledge}
              disabled={acknowledgeMutation.isPending}
              className="p-1.5 text-green-600 hover:bg-green-50 rounded title='Acknowledge'"
            >
              <CheckCircle className="w-4 h-4" />
            </button>
          )}
          <button
            onClick={handleDismiss}
            disabled={dismissMutation.isPending}
            className="p-1.5 text-gray-500 hover:bg-gray-100 rounded title='Dismiss'"
          >
            <XCircle className="w-4 h-4" />
          </button>
          {!alert.isRead && (
            <button
              onClick={handleMarkRead}
              disabled={markReadMutation.isPending}
              className="p-1.5 text-blue-600 hover:bg-blue-50 rounded title='Mark as read'"
            >
              <Eye className="w-4 h-4" />
            </button>
          )}
          <button
            onClick={() => {
              onViewDetails(alert);
              setShowActions(false);
            }}
            className="p-1.5 text-gray-500 hover:bg-gray-100 rounded title='View details'"
          >
            <Eye className="w-4 h-4" />
          </button>
          <button
            onClick={() => setShowActions(!showActions)}
            className="p-1.5 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded"
          >
            <MoreVertical className="w-4 h-4" />
          </button>
          {showActions && (
            <div className="absolute right-0 mt-1 w-36 bg-white border shadow-lg rounded-lg py-1 z-10">
              <button
                onClick={() => {
                  onViewDetails(alert);
                  setShowActions(false);
                }}
                className="w-full text-left px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50"
              >
                View Details
              </button>
              {alert.actions && alert.actions.length > 0 && (
                <>
                  <hr className="my-1" />
                  {alert.actions.map((action) => (
                    <button
                      key={action.id}
                      className="w-full text-left px-3 py-1.5 text-sm text-blue-600 hover:bg-blue-50"
                    >
                      {action.label}
                    </button>
                  ))}
                </>
              )}
            </div>
          )}
        </div>
      </td>
    </tr>
  );
}

// ============================================
// ALERT FILTERS
// ============================================

interface AlertFiltersProps {
  filters: ControlTowerFilters;
  onFiltersChange: (filters: ControlTowerFilters) => void;
  unreadCount: number;
  onToggleUnread: () => void;
  showUnreadOnly: boolean;
}

function AlertFilters({
  filters,
  onFiltersChange,
  unreadCount,
  onToggleUnread,
  showUnreadOnly,
}: AlertFiltersProps) {
  const [showAdvanced, setShowAdvanced] = useState(false);

  return (
    <div className="bg-white border rounded-lg p-4 mb-4">
      <div className="flex flex-wrap gap-4 items-end">
        <div className="flex-1 min-w-[200px]">
          <label className="block text-xs font-medium text-gray-500 mb-1">
            Search
          </label>
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              type="text"
              placeholder="Search alerts..."
              className="w-full pl-10 pr-4 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              onChange={(e) =>
                onFiltersChange({ ...filters, search: e.target.value })
              }
            />
          </div>
        </div>

        <div className="min-w-[150px]">
          <label className="block text-xs font-medium text-gray-500 mb-1">
            Severity
          </label>
          <select
            className="w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            value={filters.alertSeverities?.join(",") || ""}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                alertSeverities: e.target.value
                  ? (e.target.value.split(",") as AlertSeverity[])
                  : undefined,
              })
            }
          >
            <option value="">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
            <option value="critical,high">Critical & High</option>
          </select>
        </div>

        <div className="min-w-[150px]">
          <label className="block text-xs font-medium text-gray-500 mb-1">
            Source
          </label>
          <select
            className="w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            value={filters.alertSources?.join(",") || ""}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                alertSources: e.target.value
                  ? (e.target.value.split(",") as AlertSource[])
                  : undefined,
              })
            }
          >
            <option value="">All Sources</option>
            <option value="vehicle">Vehicle</option>
            <option value="shipment">Shipment</option>
            <option value="driver">Driver</option>
            <option value="warehouse">Warehouse</option>
            <option value="system">System</option>
          </select>
        </div>

        <label className="flex items-center gap-2 px-3 py-2 border rounded-lg text-sm cursor-pointer hover:bg-gray-50">
          <input
            type="checkbox"
            checked={showUnreadOnly}
            onChange={onToggleUnread}
            className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
          />
          <span>Unread only ({unreadCount})</span>
        </label>

        <button
          onClick={() => setShowAdvanced(!showAdvanced)}
          className="px-3 py-2 text-sm text-gray-600 hover:text-gray-900 flex items-center gap-1"
        >
          <Filter className="w-4 h-4" />
          Advanced
          {showAdvanced ? (
            <ChevronUp className="w-4 h-4" />
          ) : (
            <ChevronDown className="w-4 h-4" />
          )}
        </button>
      </div>

      {showAdvanced && (
        <div className="mt-4 flex flex-wrap gap-4 items-end pt-4 border-t">
          <div className="min-w-[150px]">
            <label className="block text-xs font-medium text-gray-500 mb-1">
              Type
            </label>
            <select
              className="w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              value={filters.alertTypes?.join(",") || ""}
              onChange={(e) =>
                onFiltersChange({
                  ...filters,
                  alertTypes: e.target.value
                    ? (e.target.value.split(",") as AlertType[])
                    : undefined,
                })
              }
            >
              <option value="">All Types</option>
              {Object.entries(ALERT_TYPE_CONFIG).map(([key, config]) => (
                <option key={key} value={key}>
                  {config.label}
                </option>
              ))}
            </select>
          </div>

          <div className="min-w-[150px]">
            <label className="block text-xs font-medium text-gray-500 mb-1">
              Date Range
            </label>
            <div className="flex gap-2">
              <input
                type="date"
                className="flex-1 px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                value={filters.dateRange?.start || ""}
                onChange={(e) =>
                  onFiltersChange({
                    ...filters,
                    dateRange: {
                      start: e.target.value,
                      end: filters.dateRange?.end || "",
                    },
                  })
                }
              />
              <input
                type="date"
                className="flex-1 px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                value={filters.dateRange?.end || ""}
                onChange={(e) =>
                  onFiltersChange({
                    ...filters,
                    dateRange: {
                      start: filters.dateRange?.start || "",
                      end: e.target.value,
                    },
                  })
                }
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ============================================
// ALERT DETAIL MODAL
// ============================================

interface AlertDetailModalProps {
  alert: Alert;
  onClose: () => void;
  onAcknowledge: (id: string) => void;
  onDismiss: (id: string) => void;
  currentUserId: string;
}

function AlertDetailModal({
  alert,
  onClose,
  onAcknowledge,
  onDismiss,
  currentUserId,
}: AlertDetailModalProps) {
  const acknowledgeMutation = useAcknowledgeAlert();
  const dismissMutation = useDismissAlert();

  const typeConfig = ALERT_TYPE_CONFIG[alert.type] || {
    label: alert.type,
    icon: <Bell className="w-4 h-4" />,
    color: "text-gray-500",
  };
  const severityConfig = SEVERITY_CONFIG[alert.severity];
  const sourceConfig = SOURCE_CONFIG[alert.source] || {
    label: alert.source,
    icon: <Bell className="w-3 h-3" />,
  };

  const handleAcknowledge = () => {
    acknowledgeMutation.mutate(
      { id: alert.id, userId: currentUserId },
      {
        onSuccess: () => onClose(),
      },
    );
  };

  const handleDismiss = () => {
    dismissMutation.mutate(
      { id: alert.id, userId: currentUserId },
      {
        onSuccess: () => onClose(),
      },
    );
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
      <div className="bg-white rounded-xl shadow-xl max-w-2xl w-full max-h-[90vh] overflow-hidden flex flex-col">
        <div className="flex items-center justify-between p-4 border-b bg-gray-50">
          <div className="flex items-center gap-3">
            <span className={typeConfig.color}>{typeConfig.icon}</span>
            <div>
              <h3 className="font-semibold text-gray-900">{alert.title}</h3>
              <p className="text-sm text-gray-500">{alert.id}</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg"
          >
            ✕
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">
                Severity
              </label>
              <span
                className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${severityConfig.bg} ${severityConfig.color}`}
              >
                {severityConfig.icon}
                {severityConfig.label}
              </span>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">
                Source
              </label>
              <div className="flex items-center gap-2">
                {sourceConfig.icon}
                <span className="text-sm text-gray-900">
                  {sourceConfig.label}
                </span>
                {alert.sourceId && (
                  <span className="font-mono text-xs text-gray-500">
                    ({alert.sourceId})
                  </span>
                )}
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">
                Type
              </label>
              <div className="flex items-center gap-2">
                <span className={typeConfig.color}>{typeConfig.icon}</span>
                <span className="text-sm text-gray-900">
                  {typeConfig.label}
                </span>
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">
                Status
              </label>
              <span
                className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${alert.isRead ? "bg-green-100 text-green-800" : "bg-blue-100 text-blue-800"}`}
              >
                {alert.isRead ? (
                  <Eye className="w-3 h-3" />
                ) : (
                  <EyeOff className="w-3 h-3" />
                )}
                {alert.isRead ? "Read" : "Unread"}
              </span>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">
                Triggered At
              </label>
              <span className="text-sm text-gray-900">
                {format(new Date(alert.triggeredAt), "MMM d, yyyy HH:mm:ss")}
              </span>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">
                Acknowledged
              </label>
              <span className="text-sm text-gray-900">
                {alert.acknowledgedAt
                  ? `${format(new Date(alert.acknowledgedAt), "MMM d, yyyy HH:mm:ss")} by ${alert.acknowledgedBy}`
                  : "Not acknowledged"}
              </span>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">
                Resolved
              </label>
              <span className="text-sm text-gray-900">
                {alert.resolvedAt
                  ? `${format(new Date(alert.resolvedAt), "MMM d, yyyy HH:mm:ss")} by ${alert.resolvedBy}`
                  : "Not resolved"}
              </span>
            </div>
          </div>

          <div className="md:col-span-2">
            <label className="block text-xs font-medium text-gray-500 mb-1">
              Message
            </label>
            <p className="text-sm text-gray-900">{alert.message}</p>
          </div>

          {alert.metadata && Object.keys(alert.metadata).length > 0 && (
            <div className="md:col-span-2">
              <label className="block text-xs font-medium text-gray-500 mb-1">
                Metadata
              </label>
              <pre className="text-xs bg-gray-900 text-green-300 p-3 rounded overflow-auto max-h-40">
                {JSON.stringify(alert.metadata, null, 2)}
              </pre>
            </div>
          )}

          {alert.actions && alert.actions.length > 0 && (
            <div className="md:col-span-2">
              <label className="block text-xs font-medium text-gray-500 mb-1">
                Available Actions
              </label>
              <div className="flex flex-wrap gap-2">
                {alert.actions.map((action) => (
                  <button
                    key={action.id}
                    className="px-3 py-1.5 bg-blue-50 text-blue-700 border border-blue-200 rounded-lg text-sm hover:bg-blue-100"
                  >
                    {action.label}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="p-4 border-t bg-gray-50 flex justify-end gap-3">
          {!alert.acknowledgedAt && (
            <button
              onClick={handleAcknowledge}
              disabled={acknowledgeMutation.isPending}
              className="px-4 py-2 bg-green-600 text-white rounded-lg text-sm font-medium hover:bg-green-700 disabled:opacity-50"
            >
              {acknowledgeMutation.isPending
                ? "Acknowledging..."
                : "Acknowledge"}
            </button>
          )}
          <button
            onClick={handleDismiss}
            disabled={dismissMutation.isPending}
            className="px-4 py-2 bg-gray-600 text-white rounded-lg text-sm font-medium hover:bg-gray-700 disabled:opacity-50"
          >
            {dismissMutation.isPending ? "Dismissing..." : "Dismiss"}
          </button>
          <button
            onClick={onClose}
            className="px-4 py-2 bg-white border text-gray-700 rounded-lg text-sm font-medium hover:bg-gray-50"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}

// ============================================
// MAIN ALERT MANAGEMENT PAGE
// ============================================

export function AlertManagementPage() {
  const [filters, setFilters] = useState<ControlTowerFilters>({});
  const [selectedAlert, setSelectedAlert] = useState<Alert | null>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [showUnreadOnly, setShowUnreadOnly] = useState(false);
  const currentUserId = "current-user-id";

  const {
    data: alerts = [],
    isLoading,
    refetch,
  } = useAlerts({ ...filters, unreadOnly: showUnreadOnly });
  const bulkAcknowledgeMutation = useBulkAcknowledgeAlerts();

  const unreadCount = alerts.filter((a) => !a.isRead).length;

  const handleBulkAcknowledge = () => {
    if (selectedIds.length === 0) return;
    bulkAcknowledgeMutation.mutate(
      { alertIds: selectedIds, userId: currentUserId },
      {
        onSuccess: () => {
          setSelectedIds([]);
          refetch();
        },
      },
    );
  };

  const handleSelectionChange = (id: string, checked: boolean) => {
    setSelectedIds((prev) =>
      checked ? [...prev, id] : prev.filter((i) => i !== id),
    );
  };

  const handleSelectAll = (checked: boolean) => {
    if (checked) {
      setSelectedIds(alerts.map((a) => a.id));
    } else {
      setSelectedIds([]);
    }
  };

  // Stats
  const stats = {
    total: alerts.length,
    unread: unreadCount,
    critical: alerts.filter((a) => a.severity === "critical").length,
    acknowledged: alerts.filter((a) => a.acknowledgedAt).length,
  };

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Alert Management</h1>
          <p className="text-sm text-gray-500 mt-1">
            Monitor and respond to operational alerts
          </p>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Total Alerts</p>
          <p className="text-2xl font-bold text-gray-900">{stats.total}</p>
        </div>
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Unread</p>
          <p className="text-2xl font-bold text-blue-600">{stats.unread}</p>
        </div>
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Critical</p>
          <p className="text-2xl font-bold text-red-500">{stats.critical}</p>
        </div>
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Acknowledged</p>
          <p className="text-2xl font-bold text-green-600">
            {stats.acknowledged}
          </p>
        </div>
      </div>

      {/* Filters */}
      <AlertFilters
        filters={filters}
        onFiltersChange={setFilters}
        unreadCount={unreadCount}
        onToggleUnread={() => setShowUnreadOnly(!showUnreadOnly)}
        showUnreadOnly={showUnreadOnly}
      />

      {/* Bulk Actions Bar */}
      {selectedIds.length > 0 && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 flex items-center justify-between">
          <span className="text-sm font-medium text-blue-900">
            {selectedIds.length} alerts selected
          </span>
          <div className="flex gap-2">
            <button
              onClick={handleBulkAcknowledge}
              disabled={bulkAcknowledgeMutation.isPending}
              className="px-3 py-1.5 text-sm bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50"
            >
              {bulkAcknowledgeMutation.isPending
                ? "Acknowledging..."
                : "Acknowledge Selected"}
            </button>
            <button
              onClick={() => setSelectedIds([])}
              className="px-3 py-1.5 text-sm border rounded-lg hover:bg-gray-100"
            >
              Clear Selection
            </button>
          </div>
        </div>
      )}

      {/* Alerts Table */}
      <div className="bg-white border rounded-lg overflow-hidden">
        {isLoading ? (
          <div className="p-8 text-center">
            <Loader2 className="w-8 h-8 animate-spin mx-auto text-blue-600 mb-2" />
            <p className="text-gray-500">Loading alerts...</p>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-3 text-center">
                      <input
                        type="checkbox"
                        checked={
                          selectedIds.length === alerts.length &&
                          alerts.length > 0
                        }
                        onChange={(e) => handleSelectAll(e.target.checked)}
                        className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                      />
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Type
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Severity
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Title / Message
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Source
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Triggered
                    </th>
                    <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {alerts.length === 0 ? (
                    <tr>
                      <td
                        colSpan={7}
                        className="px-4 py-12 text-center text-gray-500"
                      >
                        No alerts found
                      </td>
                    </tr>
                  ) : (
                    alerts.map((alert) => (
                      <AlertRow
                        key={alert.id}
                        alert={alert}
                        onAcknowledge={() => {}}
                        onDismiss={() => {}}
                        onMarkRead={() => {}}
                        onViewDetails={setSelectedAlert}
                        currentUserId={currentUserId}
                        selectedIds={selectedIds}
                        onSelectionChange={handleSelectionChange}
                      />
                    ))
                  )}
                </tbody>
              </table>
            </div>

            <div className="px-4 py-3 border-t flex items-center justify-between">
              <p className="text-sm text-gray-500">
                Showing {alerts.length} alerts
              </p>
              <div className="flex gap-2">
                <button
                  className="px-3 py-1.5 text-sm border rounded-lg hover:bg-gray-50 disabled:opacity-50"
                  disabled
                >
                  Previous
                </button>
                <button
                  className="px-3 py-1.5 text-sm border rounded-lg hover:bg-gray-50 disabled:opacity-50"
                  disabled
                >
                  Next
                </button>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Alert Detail Modal */}
      {selectedAlert && (
        <AlertDetailModal
          key={selectedAlert.id}
          alert={selectedAlert}
          onClose={() => setSelectedAlert(null)}
          onAcknowledge={() => {}}
          onDismiss={() => {}}
          currentUserId={currentUserId}
        />
      )}
    </div>
  );
}
