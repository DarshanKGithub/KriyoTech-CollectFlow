"use client";

import { useState } from "react";
import {
  useActions,
  useCreateAction,
  useStartAction,
  useCompleteAction,
  useCompleteActionStep,
  useCancelAction,
} from "@/features/control-tower/hooks";
import type {
  ActionItem,
  ActionType,
  ActionPriority,
  ActionStatus,
  ControlTowerFilters,
} from "../types";
import {
  CheckCircle,
  Clock,
  AlertTriangle,
  XCircle,
  Filter,
  Search,
  ChevronDown,
  ChevronUp,
  MoreVertical,
  Plus,
  Play,
  CheckCircle2,
  X,
  Trash2,
  Edit,
  ExternalLink,
  Loader2,
  Truck,
  MapPin,
  UserPlus,
  AlertCircle,
  RotateCcw,
  Phone,
  MessageSquare,
  FileText,
  Shield,
  Zap,
  Flag,
  ArrowUpRight,
} from "lucide-react";
import { format, formatDistanceToNow } from "date-fns";

// ============================================
// CONSTANTS
// ============================================

const ACTION_TYPE_CONFIG: Record<
  ActionType,
  { label: string; icon: React.ReactNode; color: string }
> = {
  dispatch_replacement_vehicle: {
    label: "Dispatch Replacement",
    icon: <Truck className="w-4 h-4" />,
    color: "text-blue-500",
  },
  arrange_roadside_assistance: {
    label: "Roadside Assistance",
    icon: <AlertTriangle className="w-4 h-4" />,
    color: "text-orange-500",
  },
  contact_driver: {
    label: "Contact Driver",
    icon: <Phone className="w-4 h-4" />,
    color: "text-green-500",
  },
  contact_customer: {
    label: "Contact Customer",
    icon: <MessageSquare className="w-4 h-4" />,
    color: "text-purple-500",
  },
  reroute_vehicle: {
    label: "Reroute Vehicle",
    icon: <RotateCcw className="w-4 h-4" />,
    color: "text-blue-500",
  },
  reschedule_delivery: {
    label: "Reschedule Delivery",
    icon: <MapPin className="w-4 h-4" />,
    color: "text-yellow-500",
  },
  escalate_to_manager: {
    label: "Escalate to Manager",
    icon: <ArrowUpRight className="w-4 h-4" />,
    color: "text-red-500",
  },
  file_insurance_claim: {
    label: "File Insurance Claim",
    icon: <FileText className="w-4 h-4" />,
    color: "text-purple-500",
  },
  schedule_maintenance: {
    label: "Schedule Maintenance",
    icon: <Shield className="w-4 h-4" />,
    color: "text-gray-500",
  },
  verify_pod: {
    label: "Verify POD",
    icon: <CheckCircle2 className="w-4 h-4" />,
    color: "text-green-500",
  },
  update_eta: {
    label: "Update ETA",
    icon: <Clock className="w-4 h-4" />,
    color: "text-blue-500",
  },
  custom: {
    label: "Custom Action",
    icon: <Plus className="w-4 h-4" />,
    color: "text-gray-500",
  },
};

const PRIORITY_CONFIG: Record<
  ActionPriority,
  { label: string; color: string; bg: string }
> = {
  urgent: { label: "Urgent", color: "text-red-700", bg: "bg-red-100" },
  high: { label: "High", color: "text-orange-700", bg: "bg-orange-100" },
  normal: { label: "Normal", color: "text-blue-700", bg: "bg-blue-100" },
  low: { label: "Low", color: "text-gray-700", bg: "bg-gray-100" },
};

const STATUS_CONFIG: Record<
  ActionStatus,
  { label: string; color: string; bg: string; icon: React.ReactNode }
> = {
  pending: {
    label: "Pending",
    color: "text-gray-700",
    bg: "bg-gray-100",
    icon: <Clock className="w-3 h-3" />,
  },
  assigned: {
    label: "Assigned",
    color: "text-blue-700",
    bg: "bg-blue-100",
    icon: <UserPlus className="w-3 h-3" />,
  },
  in_progress: {
    label: "In Progress",
    color: "text-yellow-700",
    bg: "bg-yellow-100",
    icon: <Play className="w-3 h-3" />,
  },
  completed: {
    label: "Completed",
    color: "text-green-700",
    bg: "bg-green-100",
    icon: <CheckCircle2 className="w-3 h-3" />,
  },
  cancelled: {
    label: "Cancelled",
    color: "text-red-700",
    bg: "bg-red-100",
    icon: <XCircle className="w-3 h-3" />,
  },
  overdue: {
    label: "Overdue",
    color: "text-red-700",
    bg: "bg-red-100",
    icon: <AlertTriangle className="w-3 h-3" />,
  },
};

const STEP_TYPE_ICONS: Record<string, React.ReactNode> = {
  manual: <FileText className="w-4 h-4" />,
  automated: <Zap className="w-4 h-4" />,
  approval: <Shield className="w-4 h-4" />,
  notification: <MessageSquare className="w-4 h-4" />,
};

// ============================================
// ACTION ROW COMPONENT
// ============================================

interface ActionRowProps {
  action: ActionItem;
  onStart: (id: string) => void;
  onComplete: (id: string) => void;
  onCancel: (id: string) => void;
  onViewDetails: (action: ActionItem) => void;
  currentUserId: string;
  selectedIds: string[];
  onSelectionChange: (id: string, checked: boolean) => void;
}

function ActionRow({
  action,
  onStart,
  onComplete,
  onCancel,
  onViewDetails,
  currentUserId,
  selectedIds,
  onSelectionChange,
}: ActionRowProps) {
  const [showActions, setShowActions] = useState(false);
  const isSelected = selectedIds.includes(action.id);
  const startMutation = useStartAction();
  const completeMutation = useCompleteAction();
  const cancelMutation = useCancelAction();

  const typeConfig = ACTION_TYPE_CONFIG[action.type] || {
    label: action.type,
    icon: <Plus className="w-4 h-4" />,
    color: "text-gray-500",
  };
  const priorityConfig = PRIORITY_CONFIG[action.priority];
  const statusConfig = STATUS_CONFIG[action.status];

  const handleStart = () => {
    startMutation.mutate({ id: action.id, userId: currentUserId });
  };

  const handleComplete = () => {
    const result = prompt("Enter completion details:");
    if (result) {
      completeMutation.mutate({ id: action.id, userId: currentUserId, result });
    }
  };

  const handleCancel = () => {
    const reason = prompt("Enter cancellation reason:");
    if (reason) {
      cancelMutation.mutate({ id: action.id, userId: currentUserId, reason });
    }
  };

  const isOverdue =
    action.dueAt &&
    new Date(action.dueAt) < new Date() &&
    !["completed", "cancelled"].includes(action.status);

  return (
    <tr
      className={`hover:bg-gray-50 transition-colors ${isOverdue ? "bg-red-25" : ""}`}
    >
      <td className="px-4 py-3">
        <input
          type="checkbox"
          checked={isSelected}
          onChange={(e) => onSelectionChange(action.id, e.target.checked)}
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
        <p className="font-medium text-gray-900 truncate max-w-xs">
          {action.title}
        </p>
        <p className="text-xs text-gray-500 truncate max-w-xs">
          {action.description}
        </p>
      </td>
      <td className="px-4 py-3">
        <span
          className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${priorityConfig.bg} ${priorityConfig.color}`}
        >
          {priorityConfig.label}
        </span>
      </td>
      <td className="px-4 py-3">
        <span
          className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${statusConfig.bg} ${statusConfig.color}`}
        >
          {statusConfig.icon}
          {statusConfig.label}
          {isOverdue && <AlertTriangle className="w-3 h-3 ml-1" />}
        </span>
      </td>
      <td className="px-4 py-3 text-sm text-gray-500">
        {action.assignedToName}
      </td>
      <td className="px-4 py-3 text-xs text-gray-500 whitespace-nowrap">
        {action.dueAt
          ? formatDistanceToNow(new Date(action.dueAt), { addSuffix: true })
          : "No due date"}
      </td>
      <td className="px-4 py-3 text-xs text-gray-500 whitespace-nowrap">
        {formatDistanceToNow(new Date(action.createdAt), { addSuffix: true })}
      </td>
      <td className="px-4 py-3">
        <div className="flex items-center justify-end gap-1">
          {action.status === "pending" && (
            <button
              onClick={handleStart}
              disabled={startMutation.isPending}
              className="p-1.5 text-blue-600 hover:bg-blue-50 rounded title='Start'"
            >
              <Play className="w-4 h-4" />
            </button>
          )}
          {action.status === "in_progress" && (
            <button
              onClick={handleComplete}
              disabled={completeMutation.isPending}
              className="p-1.5 text-green-600 hover:bg-green-50 rounded title='Complete'"
            >
              <CheckCircle2 className="w-4 h-4" />
            </button>
          )}
          {["pending", "assigned", "in_progress"].includes(action.status) && (
            <button
              onClick={handleCancel}
              disabled={cancelMutation.isPending}
              className="p-1.5 text-red-600 hover:bg-red-50 rounded title='Cancel'"
            >
              <X className="w-4 h-4" />
            </button>
          )}
          <button
            onClick={() => {
              onViewDetails(action);
              setShowActions(false);
            }}
            className="p-1.5 text-gray-500 hover:bg-gray-100 rounded title='View details'"
          >
            <ExternalLink className="w-4 h-4" />
          </button>
          <button
            onClick={() => setShowActions(!showActions)}
            className="p-1.5 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded"
          >
            <MoreVertical className="w-4 h-4" />
          </button>
          {showActions && (
            <div className="absolute right-0 mt-1 w-40 bg-white border shadow-lg rounded-lg py-1 z-10">
              <button
                onClick={() => {
                  onViewDetails(action);
                  setShowActions(false);
                }}
                className="w-full text-left px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50"
              >
                View Details
              </button>
              {action.status === "pending" && (
                <button
                  onClick={handleStart}
                  disabled={startMutation.isPending}
                  className="w-full text-left px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50"
                >
                  Start Action
                </button>
              )}
              {action.status === "in_progress" && (
                <button
                  onClick={handleComplete}
                  disabled={completeMutation.isPending}
                  className="w-full text-left px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50"
                >
                  Complete Action
                </button>
              )}
              {["pending", "assigned", "in_progress"].includes(
                action.status,
              ) && (
                <button
                  onClick={handleCancel}
                  disabled={cancelMutation.isPending}
                  className="w-full text-left px-3 py-1.5 text-sm text-gray-700 hover:bg-gray-50"
                >
                  Cancel Action
                </button>
              )}
            </div>
          )}
        </div>
      </td>
    </tr>
  );
}

// ============================================
// ACTION FILTERS
// ============================================

interface ActionFiltersProps {
  filters: ControlTowerFilters;
  onFiltersChange: (filters: ControlTowerFilters) => void;
}

function ActionFilters({ filters, onFiltersChange }: ActionFiltersProps) {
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
              placeholder="Search actions..."
              className="w-full pl-10 pr-4 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              onChange={(e) =>
                onFiltersChange({ ...filters, search: e.target.value })
              }
            />
          </div>
        </div>

        <div className="min-w-[150px]">
          <label className="block text-xs font-medium text-gray-500 mb-1">
            Status
          </label>
          <select
            className="w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            value={filters.actionStatuses?.join(",") || ""}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                actionStatuses: e.target.value
                  ? (e.target.value.split(",") as ActionStatus[])
                  : undefined,
              })
            }
          >
            <option value="">All Statuses</option>
            <option value="pending">Pending</option>
            <option value="assigned">Assigned</option>
            <option value="in_progress">In Progress</option>
            <option value="completed">Completed</option>
            <option value="cancelled">Cancelled</option>
            <option value="overdue">Overdue</option>
            <option value="pending,assigned,in_progress">Active</option>
          </select>
        </div>

        <div className="min-w-[150px]">
          <label className="block text-xs font-medium text-gray-500 mb-1">
            Priority
          </label>
          <select
            className="w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            value={filters.actionPriorities?.join(",") || ""}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                actionPriorities: e.target.value
                  ? (e.target.value.split(",") as ActionPriority[])
                  : undefined,
              })
            }
          >
            <option value="">All Priorities</option>
            <option value="urgent">Urgent</option>
            <option value="high">High</option>
            <option value="normal">Normal</option>
            <option value="low">Low</option>
            <option value="urgent,high">Urgent & High</option>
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
              value={filters.actionTypes?.join(",") || ""}
              onChange={(e) =>
                onFiltersChange({
                  ...filters,
                  actionTypes: e.target.value
                    ? (e.target.value.split(",") as ActionType[])
                    : undefined,
                })
              }
            >
              <option value="">All Types</option>
              {Object.entries(ACTION_TYPE_CONFIG).map(([key, config]) => (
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
// CREATE ACTION MODAL
// ============================================

interface CreateActionModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreate: (
    action: Omit<ActionItem, "id" | "createdAt" | "status" | "steps"> & {
      steps: Omit<ActionItem["steps"][0], "id" | "actionItemId" | "status">[];
    },
  ) => void;
}

function CreateActionModal({
  isOpen,
  onClose,
  onCreate,
}: CreateActionModalProps) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [type, setType] = useState<ActionType>("custom");
  const [priority, setPriority] = useState<ActionPriority>("normal");
  const [assignedTo, setAssignedTo] = useState("");
  const [assignedToName, setAssignedToName] = useState("");
  const [dueAt, setDueAt] = useState("");
  const [steps, setSteps] = useState<
    Array<{
      title: string;
      description: string;
      type: "manual" | "automated" | "approval" | "notification";
    }>
  >([{ title: "", description: "", type: "manual" }]);
  const createMutation = useCreateAction();

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (
      !title.trim() ||
      !description.trim() ||
      !assignedTo.trim() ||
      !assignedToName.trim()
    )
      return;

    const actionData = {
      title,
      description,
      type,
      priority,
      assignedTo,
      assignedToName,
      assignedBy: "current-user-id",
      assignedByName: "Current User",
      dueAt: dueAt || undefined,
      steps: steps
        .filter((s) => s.title.trim())
        .map((s, i) => ({
          sequence: i + 1,
          title: s.title,
          description: s.description,
          type: s.type,
        })),
    };

    createMutation.mutate(actionData, {
      onSuccess: () => {
        onClose();
        resetForm();
      },
    });
  };

  const resetForm = () => {
    setTitle("");
    setDescription("");
    setType("custom");
    setPriority("normal");
    setAssignedTo("");
    setAssignedToName("");
    setDueAt("");
    setSteps([{ title: "", description: "", type: "manual" }]);
  };

  const addStep = () => {
    setSteps([...steps, { title: "", description: "", type: "manual" }]);
  };

  const removeStep = (index: number) => {
    setSteps(steps.filter((_, i) => i !== index));
  };

  const updateStep = (index: number, field: string, value: string) => {
    setSteps(steps.map((s, i) => (i === index ? { ...s, [field]: value } : s)));
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
      <div className="bg-white rounded-xl shadow-xl max-w-3xl w-full max-h-[90vh] overflow-hidden flex flex-col">
        <div className="flex items-center justify-between p-4 border-b bg-gray-50">
          <h3 className="font-semibold text-gray-900">Create New Action</h3>
          <button
            onClick={onClose}
            className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg"
          >
            ✕
          </button>
        </div>

        <form
          onSubmit={handleSubmit}
          className="flex-1 overflow-y-auto p-4 space-y-4"
        >
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">
                Title *
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                placeholder="Action title"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">
                Type *
              </label>
              <select
                value={type}
                onChange={(e) => setType(e.target.value as ActionType)}
                className="w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              >
                {Object.entries(ACTION_TYPE_CONFIG).map(([key, config]) => (
                  <option key={key} value={key}>
                    {config.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">
                Priority *
              </label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value as ActionPriority)}
                className="w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              >
                {Object.entries(PRIORITY_CONFIG).map(([key, config]) => (
                  <option key={key} value={key}>
                    {config.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1">
                Due Date
              </label>
              <input
                type="datetime-local"
                value={dueAt}
                onChange={(e) => setDueAt(e.target.value)}
                className="w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1">
              Assigned To *
            </label>
            <div className="flex gap-2">
              <input
                type="text"
                value={assignedTo}
                onChange={(e) => setAssignedTo(e.target.value)}
                placeholder="User ID"
                className="flex-1 px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                required
              />
              <input
                type="text"
                value={assignedToName}
                onChange={(e) => setAssignedToName(e.target.value)}
                placeholder="User Name"
                className="flex-1 px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                required
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1">
              Description *
            </label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full px-3 py-2 border rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500 min-h-[80px]"
              rows={3}
              required
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="block text-xs font-medium text-gray-500">
                Action Steps
              </label>
              <button
                type="button"
                onClick={addStep}
                className="text-sm text-blue-600 hover:text-blue-700 flex items-center gap-1"
              >
                <Plus className="w-4 h-4" />
                Add Step
              </button>
            </div>
            <div className="space-y-2">
              {steps.map((step, index) => (
                <div
                  key={index}
                  className="flex gap-2 p-3 border rounded-lg bg-gray-50"
                >
                  <select
                    value={step.type}
                    onChange={(e) => updateStep(index, "type", e.target.value)}
                    className="w-32 px-2 py-1 border rounded text-sm"
                  >
                    <option value="manual">Manual</option>
                    <option value="automated">Automated</option>
                    <option value="approval">Approval</option>
                    <option value="notification">Notification</option>
                  </select>
                  <input
                    type="text"
                    value={step.title}
                    onChange={(e) => updateStep(index, "title", e.target.value)}
                    placeholder="Step title"
                    className="flex-1 px-3 py-2 border rounded-lg text-sm"
                  />
                  <input
                    type="text"
                    value={step.description}
                    onChange={(e) =>
                      updateStep(index, "description", e.target.value)
                    }
                    placeholder="Description"
                    className="flex-1 px-3 py-2 border rounded-lg text-sm"
                  />
                  {steps.length > 1 && (
                    <button
                      type="button"
                      onClick={() => removeStep(index)}
                      className="p-2 text-red-500 hover:bg-red-50 rounded"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>

          <div className="flex justify-end gap-3 pt-4 border-t">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 bg-white border text-gray-700 rounded-lg text-sm font-medium hover:bg-gray-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={createMutation.isPending}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
            >
              {createMutation.isPending ? "Creating..." : "Create Action"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

// ============================================
// ACTION DETAIL MODAL
// ============================================

interface ActionDetailModalProps {
  action: ActionItem;
  onClose: () => void;
  onStart: (id: string) => void;
  onComplete: (id: string, result: string) => void;
  onCompleteStep: (actionId: string, stepId: string, result?: string) => void;
  onCancel: (id: string, reason: string) => void;
  currentUserId: string;
}

function ActionDetailModal({
  action,
  onClose,
  onStart,
  onComplete,
  onCompleteStep,
  onCancel,
  currentUserId,
}: ActionDetailModalProps) {
  const [completionResult, setCompletionResult] = useState("");
  const [cancellationReason, setCancellationReason] = useState("");
  const [activeTab, setActiveTab] = useState<"details" | "steps" | "timeline">(
    "details",
  );
  const startMutation = useStartAction();
  const completeMutation = useCompleteAction();
  const completeStepMutation = useCompleteActionStep();
  const cancelMutation = useCancelAction();

  const typeConfig = ACTION_TYPE_CONFIG[action.type] || {
    label: action.type,
    icon: <Plus className="w-4 h-4" />,
    color: "text-gray-500",
  };
  const priorityConfig = PRIORITY_CONFIG[action.priority];
  const statusConfig = STATUS_CONFIG[action.status];

  const handleStart = () => {
    startMutation.mutate(
      { id: action.id, userId: currentUserId },
      {
        onSuccess: () => onClose(),
      },
    );
  };

  const handleComplete = () => {
    if (!completionResult.trim()) return;
    completeMutation.mutate(
      { id: action.id, userId: currentUserId, result: completionResult },
      {
        onSuccess: () => onClose(),
      },
    );
  };

  const handleCancel = () => {
    if (!cancellationReason.trim()) return;
    cancelMutation.mutate(
      { id: action.id, userId: currentUserId, reason: cancellationReason },
      {
        onSuccess: () => onClose(),
      },
    );
  };

  const handleCompleteStep = (stepId: string) => {
    const result = prompt("Enter step completion details (optional):");
    if (result !== null)
      completeStepMutation.mutate({
        actionId: action.id,
        stepId,
        userId: currentUserId,
        result,
      });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
      <div className="bg-white rounded-xl shadow-xl max-w-3xl w-full max-h-[90vh] overflow-hidden flex flex-col">
        <div className="flex items-center justify-between p-4 border-b bg-gray-50">
          <div className="flex items-center gap-3">
            <span className={typeConfig.color}>{typeConfig.icon}</span>
            <div>
              <h3 className="font-semibold text-gray-900">{action.title}</h3>
              <p className="text-sm text-gray-500">{action.id}</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg"
          >
            ✕
          </button>
        </div>

        <div className="border-b">
          <nav className="flex gap-4 p-4" aria-label="Action detail tabs">
            {[
              { id: "details", label: "Details", icon: FileText },
              { id: "steps", label: "Steps", icon: CheckCircle2 },
              { id: "timeline", label: "Timeline", icon: Clock },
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

        <div className="flex-1 overflow-y-auto p-4">
          {activeTab === "details" && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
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
                    Priority
                  </label>
                  <span
                    className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${priorityConfig.bg} ${priorityConfig.color}`}
                  >
                    {priorityConfig.label}
                  </span>
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Status
                  </label>
                  <span
                    className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${statusConfig.bg} ${statusConfig.color}`}
                  >
                    {statusConfig.icon}
                    {statusConfig.label}
                  </span>
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Assigned To
                  </label>
                  <span className="text-sm text-gray-900">
                    {action.assignedToName}
                  </span>
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Created By
                  </label>
                  <span className="text-sm text-gray-900">
                    {action.assignedByName}
                  </span>
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Created At
                  </label>
                  <span className="text-sm text-gray-900">
                    {format(new Date(action.createdAt), "MMM d, yyyy HH:mm:ss")}
                  </span>
                </div>
                {action.dueAt && (
                  <div>
                    <label className="block text-xs font-medium text-gray-500 mb-1">
                      Due At
                    </label>
                    <span
                      className={`text-sm ${new Date(action.dueAt) < new Date() && !["completed", "cancelled"].includes(action.status) ? "text-red-600" : "text-gray-900"}`}
                    >
                      {format(new Date(action.dueAt), "MMM d, yyyy HH:mm:ss")}
                      {new Date(action.dueAt) < new Date() &&
                        !["completed", "cancelled"].includes(action.status) &&
                        " (OVERDUE)"}
                    </span>
                  </div>
                )}
                {action.startedAt && (
                  <div>
                    <label className="block text-xs font-medium text-gray-500 mb-1">
                      Started At
                    </label>
                    <span className="text-sm text-gray-900">
                      {format(
                        new Date(action.startedAt),
                        "MMM d, yyyy HH:mm:ss",
                      )}
                    </span>
                  </div>
                )}
                {action.completedAt && (
                  <div>
                    <label className="block text-xs font-medium text-gray-500 mb-1">
                      Completed At
                    </label>
                    <span className="text-sm text-gray-900">
                      {format(
                        new Date(action.completedAt),
                        "MMM d, yyyy HH:mm:ss",
                      )}
                    </span>
                  </div>
                )}
              </div>

              <div>
                <label className="block text-xs font-medium text-gray-500 mb-1">
                  Description
                </label>
                <p className="text-sm text-gray-900">{action.description}</p>
              </div>

              {action.sourceExceptionId && (
                <div className="p-3 bg-gray-50 rounded-lg">
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Source Exception
                  </label>
                  <p className="text-sm font-mono text-gray-900">
                    {action.sourceExceptionId}
                  </p>
                </div>
              )}

              {action.sourceAlertId && (
                <div className="p-3 bg-gray-50 rounded-lg">
                  <label className="block text-xs font-medium text-gray-500 mb-1">
                    Source Alert
                  </label>
                  <p className="text-sm font-mono text-gray-900">
                    {action.sourceAlertId}
                  </p>
                </div>
              )}
            </div>
          )}

          {activeTab === "steps" && (
            <div className="space-y-3">
              {action.steps.length === 0 ? (
                <p className="text-gray-500 text-center py-8">
                  No steps defined
                </p>
              ) : (
                action.steps.map((step, index) => (
                  <div
                    key={step.id}
                    className="p-4 border rounded-lg bg-gray-50"
                  >
                    <div className="flex items-start gap-3">
                      <div
                        className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
                          step.status === "completed"
                            ? "bg-green-100 text-green-600"
                            : step.status === "in_progress"
                              ? "bg-yellow-100 text-yellow-600"
                              : step.status === "failed"
                                ? "bg-red-100 text-red-600"
                                : "bg-gray-100 text-gray-400"
                        }`}
                      >
                        {STEP_TYPE_ICONS[step.type] || (
                          <FileText className="w-4 h-4" />
                        )}
                      </div>
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <span className="font-medium text-gray-900">
                            {step.title}
                          </span>
                          <span
                            className={`text-xs px-2 py-0.5 rounded-full ${
                              step.status === "completed"
                                ? "bg-green-100 text-green-800"
                                : step.status === "in_progress"
                                  ? "bg-yellow-100 text-yellow-800"
                                  : step.status === "failed"
                                    ? "bg-red-100 text-red-800"
                                    : step.status === "skipped"
                                      ? "bg-gray-100 text-gray-800"
                                      : "bg-blue-100 text-blue-800"
                            }`}
                          >
                            {step.status}
                          </span>
                        </div>
                        <p className="text-sm text-gray-500 mt-1">
                          {step.description}
                        </p>
                        <div className="flex items-center gap-4 mt-2 text-xs text-gray-500">
                          <span>Type: {step.type}</span>
                          {step.assignedTo && (
                            <span>Assigned to: {step.assignedTo}</span>
                          )}
                          {step.completedAt && (
                            <span>
                              Completed:{" "}
                              {format(
                                new Date(step.completedAt),
                                "MMM d, HH:mm",
                              )}
                            </span>
                          )}
                          {step.completedBy && (
                            <span>By: {step.completedBy}</span>
                          )}
                        </div>
                        {step.result && (
                          <p className="text-sm text-gray-600 mt-2 p-2 bg-white rounded border">
                            Result: {step.result}
                          </p>
                        )}
                        {["pending", "in_progress"].includes(step.status) && (
                          <button
                            onClick={() => handleCompleteStep(step.id)}
                            className="mt-2 text-sm text-blue-600 hover:text-blue-700 flex items-center gap-1"
                          >
                            <CheckCircle2 className="w-4 h-4" />
                            Mark Complete
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {activeTab === "timeline" && (
            <div className="space-y-4">
              <div className="relative pl-4 border-l-2 border-gray-200">
                <div className="flex items-start gap-3">
                  <div className="w-3 h-3 bg-blue-500 rounded-full mt-1 flex-shrink-0" />
                  <div className="flex-1">
                    <p className="text-sm font-medium text-gray-900">
                      Action Created
                    </p>
                    <p className="text-xs text-gray-500">
                      {format(
                        new Date(action.createdAt),
                        "MMM d, yyyy HH:mm:ss",
                      )}
                    </p>
                    <p className="text-xs text-gray-500">
                      By: {action.assignedByName}
                    </p>
                  </div>
                </div>
              </div>

              {action.startedAt && (
                <div className="relative pl-4 border-l-2 border-gray-200 ml-4">
                  <div className="flex items-start gap-3">
                    <div className="w-3 h-3 bg-yellow-500 rounded-full mt-1 flex-shrink-0" />
                    <div className="flex-1">
                      <p className="text-sm font-medium text-gray-900">
                        Action Started
                      </p>
                      <p className="text-xs text-gray-500">
                        {format(
                          new Date(action.startedAt),
                          "MMM d, yyyy HH:mm:ss",
                        )}
                      </p>
                    </div>
                  </div>
                </div>
              )}

              {action.steps
                .filter((s) => s.completedAt)
                .map((step) => (
                  <div
                    key={step.id}
                    className="relative pl-4 border-l-2 border-gray-200 ml-4"
                  >
                    <div className="flex items-start gap-3">
                      <div className="w-3 h-3 bg-green-500 rounded-full mt-1 flex-shrink-0" />
                      <div className="flex-1">
                        <p className="text-sm font-medium text-gray-900">
                          Step Completed: {step.title}
                        </p>
                        <p className="text-xs text-gray-500">
                          {format(
                            new Date(step.completedAt!),
                            "MMM d, yyyy HH:mm:ss",
                          )}
                        </p>
                        {step.completedBy && (
                          <p className="text-xs text-gray-500">
                            By: {step.completedBy}
                          </p>
                        )}
                        {step.result && (
                          <p className="text-xs text-gray-600 mt-1">
                            Result: {step.result}
                          </p>
                        )}
                      </div>
                    </div>
                  </div>
                ))}

              {action.completedAt && (
                <div className="relative pl-4 border-l-2 border-gray-200 ml-4">
                  <div className="flex items-start gap-3">
                    <div className="w-3 h-3 bg-green-500 rounded-full mt-1 flex-shrink-0" />
                    <div className="flex-1">
                      <p className="text-sm font-medium text-gray-900">
                        Action Completed
                      </p>
                      <p className="text-xs text-gray-500">
                        {format(
                          new Date(action.completedAt),
                          "MMM d, yyyy HH:mm:ss",
                        )}
                      </p>
                      {action.completedBy && (
                        <p className="text-xs text-gray-500">
                          By: {action.completedBy}
                        </p>
                      )}
                      {action.metadata?.completionResult && (
                        <p className="text-xs text-gray-600 mt-1">
                          Result: {action.metadata.completionResult}
                        </p>
                      )}
                    </div>
                  </div>
                </div>
              )}

              {action.cancelledAt && (
                <div className="relative pl-4 border-l-2 border-gray-200 ml-4">
                  <div className="flex items-start gap-3">
                    <div className="w-3 h-3 bg-red-500 rounded-full mt-1 flex-shrink-0" />
                    <div className="flex-1">
                      <p className="text-sm font-medium text-gray-900">
                        Action Cancelled
                      </p>
                      <p className="text-xs text-gray-500">
                        {format(
                          new Date(action.cancelledAt),
                          "MMM d, yyyy HH:mm:ss",
                        )}
                      </p>
                      {action.cancellationReason && (
                        <p className="text-xs text-gray-600 mt-1">
                          Reason: {action.cancellationReason}
                        </p>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="p-4 border-t bg-gray-50 flex justify-end gap-3">
          {action.status === "pending" && (
            <button
              onClick={handleStart}
              disabled={startMutation.isPending}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
            >
              {startMutation.isPending ? "Starting..." : "Start Action"}
            </button>
          )}
          {action.status === "in_progress" && (
            <>
              <button
                onClick={handleComplete}
                disabled={
                  completeMutation.isPending || !completionResult.trim()
                }
                className="px-4 py-2 bg-green-600 text-white rounded-lg text-sm font-medium hover:bg-green-700 disabled:opacity-50"
              >
                {completeMutation.isPending
                  ? "Completing..."
                  : "Complete Action"}
              </button>
              <input
                type="text"
                value={completionResult}
                onChange={(e) => setCompletionResult(e.target.value)}
                placeholder="Completion details..."
                className="px-3 py-2 border rounded-lg text-sm min-w-[200px]"
              />
            </>
          )}
          {["pending", "assigned", "in_progress"].includes(action.status) && (
            <>
              <button
                onClick={handleCancel}
                disabled={
                  cancelMutation.isPending || !cancellationReason.trim()
                }
                className="px-4 py-2 bg-red-600 text-white rounded-lg text-sm font-medium hover:bg-red-700 disabled:opacity-50"
              >
                {cancelMutation.isPending ? "Cancelling..." : "Cancel Action"}
              </button>
              <input
                type="text"
                value={cancellationReason}
                onChange={(e) => setCancellationReason(e.target.value)}
                placeholder="Cancellation reason..."
                className="px-3 py-2 border rounded-lg text-sm min-w-[200px]"
              />
            </>
          )}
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
// MAIN ACTION MANAGEMENT PAGE
// ============================================

export function ActionManagementPage() {
  const [filters, setFilters] = useState<ControlTowerFilters>({});
  const [selectedAction, setSelectedAction] = useState<ActionItem | null>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const currentUserId = "current-user-id";

  const { data: actions = [], isLoading, refetch } = useActions(filters);
  const createMutation = useCreateAction();

  const handleSelectionChange = (id: string, checked: boolean) => {
    setSelectedIds((prev) =>
      checked ? [...prev, id] : prev.filter((i) => i !== id),
    );
  };

  const handleSelectAll = (checked: boolean) => {
    if (checked) {
      setSelectedIds(actions.map((a) => a.id));
    } else {
      setSelectedIds([]);
    }
  };

  const handleCreateAction = (actionData: any) => {
    createMutation.mutate(actionData, {
      onSuccess: () => {
        setShowCreateModal(false);
        refetch();
      },
    });
  };

  // Stats
  const stats = {
    total: actions.length,
    pending: actions.filter((a) => a.status === "pending").length,
    inProgress: actions.filter((a) => a.status === "in_progress").length,
    completed: actions.filter((a) => a.status === "completed").length,
    overdue: actions.filter(
      (a) =>
        a.dueAt &&
        new Date(a.dueAt) < new Date() &&
        !["completed", "cancelled"].includes(a.status),
    ).length,
  };

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">
            Action Management
          </h1>
          <p className="text-sm text-gray-500 mt-1">
            Track and manage corrective actions
          </p>
        </div>
        <button
          onClick={() => setShowCreateModal(true)}
          className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 flex items-center gap-2"
        >
          <Plus className="w-4 h-4" />
          Create Action
        </button>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Total Actions</p>
          <p className="text-2xl font-bold text-gray-900">{stats.total}</p>
        </div>
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Pending</p>
          <p className="text-2xl font-bold text-gray-600">{stats.pending}</p>
        </div>
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">In Progress</p>
          <p className="text-2xl font-bold text-yellow-600">
            {stats.inProgress}
          </p>
        </div>
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Completed</p>
          <p className="text-2xl font-bold text-green-600">{stats.completed}</p>
        </div>
        <div className="bg-white border rounded-lg p-4">
          <p className="text-sm text-gray-500">Overdue</p>
          <p className="text-2xl font-bold text-red-500">{stats.overdue}</p>
        </div>
      </div>

      {/* Filters */}
      <ActionFilters filters={filters} onFiltersChange={setFilters} />

      {/* Actions Table */}
      <div className="bg-white border rounded-lg overflow-hidden">
        {isLoading ? (
          <div className="p-8 text-center">
            <Loader2 className="w-8 h-8 animate-spin mx-auto text-blue-600 mb-2" />
            <p className="text-gray-500">Loading actions...</p>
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
                          selectedIds.length === actions.length &&
                          actions.length > 0
                        }
                        onChange={(e) => handleSelectAll(e.target.checked)}
                        className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                      />
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Type
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Title / Description
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Priority
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Status
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Assigned To
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Due
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Created
                    </th>
                    <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {actions.length === 0 ? (
                    <tr>
                      <td
                        colSpan={9}
                        className="px-4 py-12 text-center text-gray-500"
                      >
                        No actions found
                      </td>
                    </tr>
                  ) : (
                    actions.map((action) => (
                      <ActionRow
                        key={action.id}
                        action={action}
                        onStart={() => {}}
                        onComplete={() => {}}
                        onCancel={() => {}}
                        onViewDetails={setSelectedAction}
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
                Showing {actions.length} actions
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

      {/* Modals */}
      <CreateActionModal
        isOpen={showCreateModal}
        onClose={() => setShowCreateModal(false)}
        onCreate={handleCreateAction}
      />
      {selectedAction && (
        <ActionDetailModal
          key={selectedAction.id}
          action={selectedAction}
          onClose={() => setSelectedAction(null)}
          onStart={() => {}}
          onComplete={() => {}}
          onCompleteStep={() => {}}
          onCancel={() => {}}
          currentUserId={currentUserId}
        />
      )}
    </div>
  );
}
