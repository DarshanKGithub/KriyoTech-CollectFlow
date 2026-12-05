"use client";

import { useState } from "react";
import {
  useExceptions,
  useAcknowledgeException,
  useResolveException,
  useEscalateException,
  useCreateException,
} from "@/features/control-tower/hooks";
import type {
  ShipmentException,
  ExceptionType,
  ExceptionSeverity,
  ExceptionStatus,
  ControlTowerFilters,
} from "../types";
import {
  AlertTriangle,
  CheckCircle,
  Clock,
  AlertCircle,
  TrendingUp,
  XCircle,
  Filter,
  Search,
  ChevronDown,
  ChevronUp,
  MoreVertical,
  MessageSquare,
  UserPlus,
  ExternalLink,
  Loader2,
  Bell,
  Flag,
  Archive,
} from "lucide-react";
import { format, formatDistanceToNow } from "date-fns";

// ============================================
// TYPES & CONSTANTS
// ============================================

const EXCEPTION_TYPES: {
  value: ExceptionType;
  label: string;
  icon: React.ReactNode;
}[] = [
  { value: "delay", label: "Delay", icon: <Clock className="w-4 h-4" /> },
  {
    value: "breakdown",
    label: "Breakdown",
    icon: <AlertTriangle className="w-4 h-4" />,
  },
  {
    value: "route_deviation",
    label: "Route Deviation",
    icon: <Flag className="w-4 h-4" />,
  },
  {
    value: "geofence_breach",
    label: "Geofence Breach",
    icon: <AlertCircle className="w-4 h-4" />,
  },
  {
    value: "detention",
    label: "Detention",
    icon: <Clock className="w-4 h-4" />,
  },
  {
    value: "temperature_excursion",
    label: "Temp Excursion",
    icon: <AlertTriangle className="w-4 h-4" />,
  },
  {
    value: "driver_issue",
    label: "Driver Issue",
    icon: <UserPlus className="w-4 h-4" />,
  },
  {
    value: "document_missing",
    label: "Document Missing",
    icon: <AlertCircle className="w-4 h-4" />,
  },
  {
    value: "customer_unavailable",
    label: "Customer Unavailable",
    icon: <MessageSquare className="w-4 h-4" />,
  },
  {
    value: "weather",
    label: "Weather",
    icon: <AlertTriangle className="w-4 h-4" />,
  },
  { value: "traffic", label: "Traffic", icon: <Flag className="w-4 h-4" /> },
  { value: "other", label: "Other", icon: <AlertCircle className="w-4 h-4" /> },
];

const SEVERITY_OPTIONS: {
  value: ExceptionSeverity;
  label: string;
  color: string;
}[] = [
  { value: "critical", label: "Critical", color: "bg-red-500" },
  { value: "warning", label: "Warning", color: "bg-yellow-500" },
  { value: "info", label: "Info", color: "bg-blue-500" },
];

const STATUS_OPTIONS: {
  value: ExceptionStatus;
  label: string;
  color: string;
}[] = [
  { value: "open", label: "Open", color: "bg-red-100 text-red-800" },
  {
    value: "acknowledged",
    label: "Acknowledged",
    color: "bg-yellow-100 text-yellow-800",
  },
  {
    value: "in_progress",
    label: "In Progress",
    color: "bg-blue-100 text-blue-800",
  },
  {
    value: "resolved",
    label: "Resolved",
    color: "bg-green-100 text-green-800",
  },
  {
    value: "escalated",
    label: "Escalated",
    color: "bg-purple-100 text-purple-800",
  },
  { value: "closed", label: "Closed", color: "bg-gray-100 text-gray-600" },
];

// ============================================
// EXCEPTION ROW COMPONENT
// ============================================

interface ExceptionRowProps {
  exception: ShipmentException;
  onAcknowledge: (id: string) => void;
  onResolve: (id: string) => void;
  onEscalate: (id: string) => void;
  onViewDetails: (exception: ShipmentException) => void;
  currentUserId: string;
}

function ExceptionRow({
  exception,
  onAcknowledge,
  onResolve,
  onEscalate,
  onViewDetails,
  currentUserId,
}: ExceptionRowProps) {
  const [showActions, setShowActions] = useState(false);
  const acknowledgeMutation = useAcknowledgeException();
  const resolveMutation = useResolveException();
  const escalateMutation = useEscalateException();

  const handleAcknowledge = () => {
    acknowledgeMutation.mutate({ id: exception.id, userId: currentUserId });
  };

  const handleResolve = () => {
    const resolution = prompt("Enter resolution details:");
    if (resolution) {
      resolveMutation.mutate({
        id: exception.id,
        resolution,
        userId: currentUserId,
      });
    }
  };

  const handleEscalate = () => {
    const escalatedTo = prompt("Enter user ID to escalate to:");
    const reason = prompt("Enter escalation reason:");
    if (escalatedTo && reason) {
      escalateMutation.mutate({ id: exception.id, escalatedTo, reason });
    }
  };

  const getSeverityColor = (severity: ExceptionSeverity) => {
    switch (severity) {
      case "critical":
        return "bg-red-500";
      case "warning":
        return "bg-yellow-500";
      case "info":
        return "bg-blue-500";
    }
  };

  const getStatusConfig = (status: ExceptionStatus) => {
    return (
      STATUS_OPTIONS.find((s) => s.value === status) || {
        label: status,
        color: "bg-gray-100 text-gray-800",
      }
    );
  };

  const getTypeConfig = (type: ExceptionType) => {
    return (
      EXCEPTION_TYPES.find((t) => t.value === type) || {
        label: type,
        icon: <AlertCircle className="w-4 h-4" />,
      }
    );
  };

  return (
    <tr className="hover:bg-gray-50 transition-colors">
      <td className="px-4 py-3">
        <div className="flex items-center gap-2">
          <span
            className={`w-2 h-2 rounded-full ${getSeverityColor(exception.severity)}`}
          />
          <span className="font-mono text-xs text-gray-500">
            {exception.id.slice(0, 8)}
          </span>
        </div>
      </td>
      <td className="px-4 py-3">
        <div className="flex items-center gap-2">
          <span className="text-gray-400">
            {getTypeConfig(exception.type).icon}
          </span>
          <span className="text-sm font-medium">
            {getTypeConfig(exception.type).label}
          </span>
        </div>
      </td>
      <td className="px-4 py-3">
        <p className="font-medium text-gray-900 truncate max-w-xs">
          {exception.title}
        </p>
        <p className="text-xs text-gray-500 truncate max-w-xs">
          {exception.description}
        </p>
      </td>
      <td className="px-4 py-3">
        <span
          className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${getStatusConfig(exception.status).color}`}
        >
          {getStatusConfig(exception.status).label}
        </span>
      </td>
      <td className="px-4 py-3 text-sm text-gray-500">
        {exception.relatedVehicleId ? (
          <span className="font-mono">
            {exception.relatedVehicleId.slice(0, 10)}
          </span>
        ) : (
          <span className="text-gray-400">-</span>
        )}
      </td>
      <td className="px-4 py-3 text-sm text-gray-500">
        {exception.assignedToName || "Unassigned"}
      </td>
      <td className="px-4 py-3 text-xs text-gray-500 whitespace-nowrap">
        {formatDistanceToNow(new Date(exception.detectedAt), {
          addSuffix: true,
        })}
      </td>
      <td className="px-4 py-3">
        <div className="flex items-center gap-1">
          <button
            onClick={() => setShowActions(!showActions)}
            className="p-1.5 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded"
            aria-label="More actions"
          >
            <MoreVertical className="w-4 h-4" />
          </button>
          {showActions && (
            <div className="absolute right-0 mt-1 w-40 bg-white border shadow-lg rounded-lg py-1 z-10">
              <button
                onClick={() => {
                  onViewDetails(exception);
                  setShowActions(false);
                }}
                className="w-full text-left px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50 flex items-center gap-2"
              >
                <ExternalLink className="w-4 h-4" />
                View Details
              </button>
              {exception.status === "open" && (
                <button
                  onClick={handleAcknowledge}
                  disabled={acknowledgeMutation.isPending}
                  className="w-full text-left px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50 flex items-center gap-2"
                >
                  <CheckCircle className="w-4 h-4" />
                  Acknowledge
                </button>
              )}
              {["acknowledged", "in_progress"].includes(exception.status) && (
                <button
                  onClick={handleResolve}
                  disabled={resolveMutation.isPending}
                  className="w-full text-left px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50 flex items-center gap-2"
                >
                  <Archive className="w-4 h-4" />
                  Resolve
                </button>
              )}
              <button
                onClick={handleEscalate}
                disabled={escalateMutation.isPending}
                className="w-full text-left px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50 flex items-center gap-2"
              >
                <TrendingUp className="w-4 h-4" />
                Escalate
              </button>
            </div>
          )}
        </div>
      </td>
    </tr>
  );
}

// ============================================
// EXCEPTION FILTERS COMPONENT
// ============================================

interface ExceptionFiltersProps {
  filters: ControlTowerFilters;
  onFiltersChange: (filters: ControlTowerFilters) => void;
}

function ExceptionFilters({ filters, onFiltersChange }: ExceptionFiltersProps) {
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
              placeholder="Search exceptions..."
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
            value={filters.exceptionSeverities?.join(",") || ""}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                exceptionSeverities: e.target.value
                  ? (e.target.value.split(",") as ExceptionSeverity[])
                  : undefined,
              })
            }
          >
            <option value="">All Severities</option>
            <option value="critical">Critical</option>
            <option value="warning">Warning</option>
            <option value="info">Info</option>
            <option value="critical,warning">Critical & Warning</option>
          </select>
        </div>

        <div className="min-w-[150px]">
          <label className="block text-xs font-medium text-gray-500 mb-1">
            Status
          </label>
          <select
            className="w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            value={filters.exceptionStatuses?.join(",") || ""}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                exceptionStatuses: e.target.value
                  ? (e.target.value.split(",") as ExceptionStatus[])
                  : undefined,
              })
            }
          >
            <option value="">All Statuses</option>
            <option value="open">Open</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="in_progress">In Progress</option>
            <option value="resolved">Resolved</option>
            <option value="escalated">Escalated</option>
            <option value="closed">Closed</option>
          </select>
        </div>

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
              value={filters.exceptionTypes?.join(",") || ""}
              onChange={(e) =>
                onFiltersChange({
                  ...filters,
                  exceptionTypes: e.target.value
                    ? (e.target.value.split(",") as ExceptionType[])
                    : undefined,
                })
              }
            >
              <option value="">All Types</option>
              {EXCEPTION_TYPES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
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
// EXCEPTION DETAIL MODAL
// ============================================

interface ExceptionDetailModalProps {
  exception: ShipmentException;
  onClose: () => void;
  onAcknowledge: (id: string) => void;
  onResolve: (id: string, resolution: string) => void;
  onEscalate: (id: string, escalatedTo: string, reason: string) => void;
  currentUserId: string;
}

function ExceptionDetailModal({
  exception,
  onClose,
  onAcknowledge,
  onResolve,
  onEscalate,
  currentUserId,
}: ExceptionDetailModalProps) {
  const [resolution, setResolution] = useState("");
  const [escalatedTo, setEscalatedTo] = useState("");
  const [escalationReason, setEscalationReason] = useState("");
  const [activeTab, setActiveTab] = useState<
    "details" | "timeline" | "actions"
  >("details");

  const acknowledgeMutation = useAcknowledgeException();
  const resolveMutation = useResolveException();
  const escalateMutation = useEscalateException();

  const handleAcknowledge = () => {
    acknowledgeMutation.mutate(
      { id: exception.id, userId: currentUserId },
      {
        onSuccess: () => onClose(),
      },
    );
  };

  const handleResolve = () => {
    if (!resolution.trim()) return;
    resolveMutation.mutate(
      { id: exception.id, resolution, userId: currentUserId },
      {
        onSuccess: () => onClose(),
      },
    );
  };

  const handleEscalate = () => {
    if (!escalatedTo.trim() || !escalationReason.trim()) return;
    escalateMutation.mutate(
      { id: exception.id, escalatedTo, reason: escalationReason },
      {
        onSuccess: () => onClose(),
      },
    );
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
      <div className="bg-white rounded-xl shadow-xl max-w-3xl w-full max-h-[90vh] overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b bg-gray-50">
          <div className="flex items-center gap-3">
            <span
              className={`w-3 h-3 rounded-full ${exception.severity === "critical" ? "bg-red-500" : exception.severity === "warning" ? "bg-yellow-500" : "bg-blue-500"} animate-pulse`}
            />
            <div>
              <h3 className="font-semibold text-gray-900">{exception.title}</h3>
              <p className="text-sm text-gray-500">{exception.id}</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg"
          >
            ✕
          </button>
        </div>

        {/* Tabs */}
        <div className="border-b">
          <nav className="flex gap-4 p-4" aria-label="Exception detail tabs">
            {[
              { id: "details", label: "Details", icon: AlertTriangle },
              { id: "timeline", label: "Timeline", icon: Clock },
              { id: "actions", label: "Actions", icon: Flag },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as typeof activeTab)}
                className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                  activeTab === tab.id
                    ? "bg-blue-50 text-blue-700 border-b-2 border-blue-500"
                    : "text-gray-500 hover:text-gray-700 hover:bg-gray-50"
                }`}
              >
                <tab.icon className="w-4 h-4" />
                {tab.label}
              </button>
            ))}
          </nav>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-4">
          {activeTab === "details" && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Severity
                  </label>
                  <span
                    className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${
                      exception.severity === "critical"
                        ? "bg-red-100 text-red-800"
                        : exception.severity === "warning"
                          ? "bg-yellow-100 text-yellow-800"
                          : "bg-blue-100 text-blue-800"
                    }`}
                  >
                    {exception.severity.charAt(0).toUpperCase() +
                      exception.severity.slice(1)}
                  </span>
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Status
                  </label>
                  <span
                    className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${STATUS_OPTIONS.find((s) => s.value === exception.status)?.color || "bg-gray-100 text-gray-800"}`}
                  >
                    {STATUS_OPTIONS.find((s) => s.value === exception.status)
                      ?.label || exception.status}
                  </span>
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Type
                  </label>
                  <span className="text-sm text-gray-900">
                    {EXCEPTION_TYPES.find((t) => t.value === exception.type)
                      ?.label || exception.type}
                  </span>
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Detected By
                  </label>
                  <span className="text-sm text-gray-900 capitalize">
                    {exception.detectedBy}
                  </span>
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Detected At
                  </label>
                  <span className="text-sm text-gray-900">
                    {format(
                      new Date(exception.detectedAt),
                      "MMM d, yyyy HH:mm:ss",
                    )}
                  </span>
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Assigned To
                  </label>
                  <span className="text-sm text-gray-900">
                    {exception.assignedToName || "Unassigned"}
                  </span>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-500 mb-1">
                  Description
                </label>
                <p className="text-sm text-gray-900">{exception.description}</p>
              </div>

              {exception.relatedVehicleId && (
                <div className="p-3 bg-gray-50 rounded-lg">
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Related Vehicle
                  </label>
                  <p className="text-sm font-mono text-gray-900">
                    {exception.relatedVehicleId}
                  </p>
                </div>
              )}

              {exception.relatedTripId && (
                <div className="p-3 bg-gray-50 rounded-lg">
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Related Trip
                  </label>
                  <p className="text-sm font-mono text-gray-900">
                    {exception.relatedTripId}
                  </p>
                </div>
              )}

              {exception.metadata &&
                Object.keys(exception.metadata).length > 0 && (
                  <div>
                    <label className="block text-xs font-medium text-gray-500 mb-1">
                      Metadata
                    </label>
                    <pre className="text-xs bg-gray-900 text-green-300 p-3 rounded overflow-auto max-h-40">
                      {JSON.stringify(exception.metadata, null, 2)}
                    </pre>
                  </div>
                )}
            </div>
          )}

          {activeTab === "timeline" && (
            <div className="space-y-4">
              <div className="relative pl-4 border-l-2 border-gray-200">
                <div className="flex items-start gap-3">
                  <div className="w-3 h-3 bg-red-500 rounded-full mt-1 flex-shrink-0" />
                  <div className="flex-1">
                    <p className="text-sm font-medium text-gray-900">
                      Exception Detected
                    </p>
                    <p className="text-xs text-gray-500">
                      {format(
                        new Date(exception.detectedAt),
                        "MMM d, yyyy HH:mm:ss",
                      )}
                    </p>
                    <p className="text-xs text-gray-500">
                      Detected by: {exception.detectedBy}
                    </p>
                  </div>
                </div>
              </div>

              {exception.status !== "open" && (
                <div className="relative pl-4 border-l-2 border-gray-200 ml-4">
                  <div className="flex items-start gap-3">
                    <div className="w-3 h-3 bg-yellow-500 rounded-full mt-1 flex-shrink-0" />
                    <div className="flex-1">
                      <p className="text-sm font-medium text-gray-900">
                        Status Changed to{" "}
                        {
                          STATUS_OPTIONS.find(
                            (s) => s.value === exception.status,
                          )?.label
                        }
                      </p>
                      <p className="text-xs text-gray-500">
                        By: {exception.assignedToName || "System"}
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {exception.acknowledgedAt && (
                <div className="relative pl-4 border-l-2 border-gray-200 ml-4">
                  <div className="flex items-start gap-3">
                    <div className="w-3 h-3 bg-blue-500 rounded-full mt-1 flex-shrink-0" />
                    <div className="flex-1">
                      <p className="text-sm font-medium text-gray-900">
                        Acknowledged
                      </p>
                      <p className="text-xs text-gray-500">
                        {format(
                          new Date(exception.acknowledgedAt),
                          "MMM d, yyyy HH:mm:ss",
                        )}
                      </p>
                      <p className="text-xs text-gray-500">
                        By: {exception.acknowledgedBy || "Unknown"}
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {exception.resolvedAt && (
                <div className="relative pl-4 border-l-2 border-gray-200 ml-4">
                  <div className="flex items-start gap-3">
                    <div className="w-3 h-3 bg-green-500 rounded-full mt-1 flex-shrink-0" />
                    <div className="flex-1">
                      <p className="text-sm font-medium text-gray-900">
                        Resolved
                      </p>
                      <p className="text-xs text-gray-500">
                        {format(
                          new Date(exception.resolvedAt),
                          "MMM d, yyyy HH:mm:ss",
                        )}
                      </p>
                      <p className="text-xs text-gray-500">
                        By: {exception.resolvedBy || "Unknown"}
                      </p>
                      <p className="text-xs text-gray-600 mt-1">
                        Resolution: {exception.resolution}
                      </p>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {activeTab === "actions" && (
            <div className="space-y-4">
              {exception.status === "open" && (
                <div className="p-4 bg-blue-50 rounded-lg border border-blue-200">
                  <h4 className="font-medium text-blue-900 mb-2">
                    Acknowledge Exception
                  </h4>
                  <p className="text-sm text-blue-700 mb-3">
                    Confirm you&apos;ve seen this exception and will take
                    action.
                  </p>
                  <button
                    onClick={handleAcknowledge}
                    disabled={acknowledgeMutation.isPending}
                    className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
                  >
                    {acknowledgeMutation.isPending
                      ? "Acknowledging..."
                      : "Acknowledge"}
                  </button>
                </div>
              )}

              {["acknowledged", "in_progress"].includes(exception.status) && (
                <div className="p-4 bg-green-50 rounded-lg border border-green-200">
                  <h4 className="font-medium text-green-900 mb-2">
                    Resolve Exception
                  </h4>
                  <textarea
                    value={resolution}
                    onChange={(e) => setResolution(e.target.value)}
                    placeholder="Enter resolution details..."
                    className="w-full p-2 border rounded-lg text-sm mb-3 min-h-[80px]"
                    rows={3}
                  />
                  <button
                    onClick={handleResolve}
                    disabled={resolveMutation.isPending || !resolution.trim()}
                    className="px-4 py-2 bg-green-600 text-white rounded-lg text-sm font-medium hover:bg-green-700 disabled:opacity-50"
                  >
                    {resolveMutation.isPending ? "Resolving..." : "Resolve"}
                  </button>
                </div>
              )}

              <div className="p-4 bg-purple-50 rounded-lg border border-purple-200">
                <h4 className="font-medium text-purple-900 mb-2">
                  Escalate Exception
                </h4>
                <div className="space-y-2 mb-3">
                  <input
                    type="text"
                    value={escalatedTo}
                    onChange={(e) => setEscalatedTo(e.target.value)}
                    placeholder="User ID to escalate to"
                    className="w-full p-2 border rounded-lg text-sm"
                  />
                  <textarea
                    value={escalationReason}
                    onChange={(e) => setEscalationReason(e.target.value)}
                    placeholder="Escalation reason"
                    className="w-full p-2 border rounded-lg text-sm min-h-[60px]"
                    rows={2}
                  />
                </div>
                <button
                  onClick={handleEscalate}
                  disabled={
                    escalateMutation.isPending ||
                    !escalatedTo.trim() ||
                    !escalationReason.trim()
                  }
                  className="px-4 py-2 bg-purple-600 text-white rounded-lg text-sm font-medium hover:bg-purple-700 disabled:opacity-50"
                >
                  {escalateMutation.isPending ? "Escalating..." : "Escalate"}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// ============================================
// MAIN EXCEPTION MANAGEMENT PAGE
// ============================================

export function ExceptionManagementPage() {
  const [filters, setFilters] = useState<ControlTowerFilters>({});
  const [selectedException, setSelectedException] =
    useState<ShipmentException | null>(null);
  const currentUserId = "current-user-id"; // In real app, get from auth context

  const { data: exceptions = [], isLoading, refetch } = useExceptions(filters);
  const acknowledgeMutation = useAcknowledgeException();
  const resolveMutation = useResolveException();
  const escalateMutation = useEscalateException();

  const handleAcknowledge = (id: string) => {
    acknowledgeMutation.mutate(
      { id, userId: currentUserId },
      {
        onSuccess: () => refetch(),
      },
    );
  };

  const handleResolve = (id: string) => {
    const resolution = prompt("Enter resolution details:");
    if (resolution) {
      resolveMutation.mutate(
        { id, resolution, userId: currentUserId },
        {
          onSuccess: () => refetch(),
        },
      );
    }
  };

  const handleEscalate = (id: string) => {
    const escalatedTo = prompt("Enter user ID to escalate to:");
    const reason = prompt("Enter escalation reason:");
    if (escalatedTo && reason) {
      escalateMutation.mutate(
        { id, escalatedTo, reason },
        {
          onSuccess: () => refetch(),
        },
      );
    }
  };

  const handleViewDetails = (exception: ShipmentException) => {
    setSelectedException(exception);
  };

  // Stats
  const stats = {
    total: exceptions.length,
    open: exceptions.filter((e) => e.status === "open").length,
    critical: exceptions.filter((e) => e.severity === "critical").length,
    inProgress: exceptions.filter((e) => e.status === "in_progress").length,
    resolvedToday: exceptions.filter(
      (e) =>
        e.status === "resolved" &&
        e.resolvedAt &&
        new Date(e.resolvedAt) > new Date(new Date().setHours(0, 0, 0, 0)),
    ).length,
  };

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">
            Exception Management
          </h1>
          <p className="text-sm text-gray-500 mt-1">
            Track and resolve operational exceptions
          </p>
        </div>
        <button className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4" />
          Create Exception
        </button>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Total Exceptions</p>
          <p className="text-2xl font-bold text-gray-900">{stats.total}</p>
        </div>
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Open</p>
          <p className="text-2xl font-bold text-red-600">{stats.open}</p>
        </div>
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Critical</p>
          <p className="text-2xl font-bold text-red-500">{stats.critical}</p>
        </div>
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Resolved Today</p>
          <p className="text-2xl font-bold text-green-600">
            {stats.resolvedToday}
          </p>
        </div>
      </div>

      {/* Filters */}
      <ExceptionFilters filters={filters} onFiltersChange={setFilters} />

      {/* Exceptions Table */}
      <div className="bg-white border rounded-lg overflow-hidden">
        {isLoading ? (
          <div className="p-8 text-center">
            <Loader2 className="w-8 h-8 animate-spin mx-auto text-blue-600 mb-2" />
            <p className="text-gray-500">Loading exceptions...</p>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      ID
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Type
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Title / Description
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Status
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Vehicle
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Assigned To
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Detected
                    </th>
                    <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {exceptions.length === 0 ? (
                    <tr>
                      <td
                        colSpan={8}
                        className="px-4 py-12 text-center text-gray-500"
                      >
                        No exceptions found
                      </td>
                    </tr>
                  ) : (
                    exceptions.map((exception) => (
                      <ExceptionRow
                        key={exception.id}
                        exception={exception}
                        onAcknowledge={handleAcknowledge}
                        onResolve={handleResolve}
                        onEscalate={handleEscalate}
                        onViewDetails={handleViewDetails}
                        currentUserId={currentUserId}
                      />
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {/* Pagination placeholder */}
            <div className="px-4 py-3 border-t flex items-center justify-between">
              <p className="text-sm text-gray-500">
                Showing {exceptions.length} exceptions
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

      {/* Exception Detail Modal */}
      {selectedException && (
        <ExceptionDetailModal
          key={selectedException.id}
          exception={selectedException}
          onClose={() => setSelectedException(null)}
          onAcknowledge={handleAcknowledge}
          onResolve={handleResolve}
          onEscalate={handleEscalate}
          currentUserId={currentUserId}
        />
      )}
    </div>
  );
}
