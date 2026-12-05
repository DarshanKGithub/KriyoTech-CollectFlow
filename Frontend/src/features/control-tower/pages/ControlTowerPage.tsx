"use client";

import { useState } from "react";
import { useControlTowerDashboard } from "../hooks";
import type { ControlTowerDashboardData } from "../types";
import {
  ControlTowerDashboard,
  ExceptionManagementPage,
  AlertManagementPage,
  ActionManagementPage,
  VehicleTrackingMap,
} from "@/features/control-tower/components";
import {
  LayoutDashboard,
  MapPin,
  AlertTriangle,
  Bell,
  CheckCircle,
  Truck,
  Settings,
  BarChart2,
  Zap,
} from "lucide-react";

// ============================================
// TYPES
// ============================================

type ControlTowerTab =
  | "overview"
  | "map"
  | "exceptions"
  | "alerts"
  | "actions"
  | "analytics"
  | "settings";

interface TabConfig {
  id: ControlTowerTab;
  label: string;
  icon: React.ReactNode;
  description: string;
}

const TABS: TabConfig[] = [
  {
    id: "overview",
    label: "Overview",
    icon: <LayoutDashboard className="w-5 h-5" />,
    description: "Real-time KPIs and operational summary",
  },
  {
    id: "map",
    label: "Live Map",
    icon: <MapPin className="w-5 h-5" />,
    description: "Live fleet tracking and vehicle positions",
  },
  {
    id: "exceptions",
    label: "Exceptions",
    icon: <AlertTriangle className="w-5 h-5" />,
    description: "Manage operational exceptions and disruptions",
  },
  {
    id: "alerts",
    label: "Alerts",
    icon: <Bell className="w-5 h-5" />,
    description: "Real-time alerts and notifications",
  },
  {
    id: "actions",
    label: "Actions",
    icon: <CheckCircle className="w-5 h-5" />,
    description: "Corrective action workflows and tasks",
  },
  {
    id: "analytics",
    label: "Analytics",
    icon: <BarChart2 className="w-5 h-5" />,
    description: "Predictive insights and performance trends",
  },
  {
    id: "settings",
    label: "Settings",
    icon: <Settings className="w-5 h-5" />,
    description: "Control Tower configuration",
  },
];

// ============================================
// MAIN CONTROL TOWER PAGE
// ============================================

export function ControlTowerPage() {
  const [activeTab, setActiveTab] = useState<ControlTowerTab>("overview");
  const [sidebarOpen, setSidebarOpen] = useState(true);

  const { data: dashboardData, isLoading } = useControlTowerDashboard();

  // Get counts for badges
  const exceptionCount = dashboardData?.activeExceptions?.length || 0;
  const alertCount =
    dashboardData?.activeAlerts?.filter((a) => !a.isRead).length || 0;
  const actionCount =
    dashboardData?.pendingActions?.filter(
      (a) => a.status === "pending" || a.status === "assigned",
    ).length || 0;
  const criticalCount =
    dashboardData?.activeExceptions?.filter((e) => e.severity === "critical")
      .length || 0;

  const renderTabContent = () => {
    switch (activeTab) {
      case "overview":
        return <ControlTowerDashboard />;
      case "map":
        return (
          <VehicleTrackingMap
            vehicles={dashboardData?.vehicleLocations || []}
            height={600}
          />
        );
      case "exceptions":
        return <ExceptionManagementPage />;
      case "alerts":
        return <AlertManagementPage />;
      case "actions":
        return <ActionManagementPage />;
      case "analytics":
        return <AnalyticsTab dashboardData={dashboardData} />;
      case "settings":
        return <SettingsTab />;
      default:
        return <ControlTowerDashboard />;
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Top Navigation */}
      <header className="bg-white border-b border-gray-200 sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-4">
              <button
                onClick={() => setSidebarOpen(!sidebarOpen)}
                className="lg:hidden p-2 text-gray-500 hover:text-gray-700 hover:bg-gray-100 rounded-lg"
              >
                <svg
                  className="w-6 h-6"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M4 6h16M4 12h16M4 18h16"
                  />
                </svg>
              </button>
              <div className="flex items-center gap-2">
                <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
                  <Zap className="w-5 h-5 text-white" />
                </div>
                <span className="text-xl font-bold text-gray-900">
                  Control Tower
                </span>
              </div>
            </div>

            <div className="flex items-center gap-4">
              {/* Critical indicator */}
              {criticalCount > 0 && (
                <div className="relative">
                  <button className="flex items-center gap-2 px-3 py-1.5 bg-red-50 text-red-700 rounded-lg text-sm font-medium hover:bg-red-100">
                    <AlertTriangle className="w-4 h-4" />
                    <span>{criticalCount} Critical</span>
                  </button>
                </div>
              )}

              {/* Notification bell */}
              <button className="relative p-2 text-gray-500 hover:text-gray-700 hover:bg-gray-100 rounded-lg">
                <Bell className="w-5 h-5" />
                {alertCount + actionCount > 0 && (
                  <span className="absolute -top-1 -right-1 w-5 h-5 bg-red-500 text-white text-xs font-medium rounded-full flex items-center justify-center">
                    {alertCount + actionCount > 9
                      ? "9+"
                      : alertCount + actionCount}
                  </span>
                )}
              </button>
            </div>
          </div>
        </div>
      </header>

      <div className="flex">
        {/* Sidebar */}
        <aside
          className={`fixed lg:static inset-y-0 left-0 z-50 w-64 bg-white border-r border-gray-200 transition-transform duration-300 ease-in-out ${
            sidebarOpen ? "translate-x-0" : "-translate-x-full"
          }`}
          aria-label="Control Tower Navigation"
        >
          <nav
            className="p-4 space-y-1"
            role="navigation"
            aria-label="Main navigation"
          >
            {TABS.map((tab) => {
              let badge: number | undefined;
              if (tab.id === "exceptions") badge = exceptionCount;
              if (tab.id === "alerts") badge = alertCount;
              if (tab.id === "actions") badge = actionCount;

              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    activeTab === tab.id
                      ? "bg-blue-50 text-blue-700 border-l-4 border-blue-500 pl-2"
                      : "text-gray-600 hover:bg-gray-50 hover:text-gray-900"
                  }`}
                >
                  <span className="flex-shrink-0">{tab.icon}</span>
                  <span className="flex-1 text-left">{tab.label}</span>
                  {badge !== undefined && badge > 0 && (
                    <span
                      className={`flex-shrink-0 px-2 py-0.5 text-xs font-medium rounded-full ${
                        badge > 0 && tab.id === "exceptions"
                          ? "bg-red-100 text-red-700"
                          : badge > 0
                            ? "bg-blue-100 text-blue-700"
                            : "bg-gray-100 text-gray-500"
                      }`}
                    >
                      {badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          <div className="absolute bottom-0 left-0 right-0 p-4 border-t lg:static">
            <div className="p-3 bg-gray-50 rounded-lg text-xs text-gray-500">
              <p className="font-medium text-gray-900 mb-1">Maturity Level</p>
              <p>Diagnostic Control Tower</p>
              <p className="mt-1 text-xs text-gray-400">
                Level 2/4 - Identifies why issues happen
              </p>
            </div>
          </div>
        </aside>

        {/* Mobile sidebar overlay */}
        {sidebarOpen && (
          <div
            className="fixed inset-0 bg-black/50 z-40 lg:hidden"
            onClick={() => setSidebarOpen(false)}
            aria-hidden="true"
          />
        )}

        {/* Main Content */}
        <main className="flex-1 lg:ml-0 min-h-[calc(100vh-4rem)]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
            {/* Tab Header */}
            <div className="mb-6">
              {(() => {
                const currentTab = TABS.find((t) => t.id === activeTab)!;
                return (
                  <>
                    <h1 className="text-2xl font-bold text-gray-900 flex items-center gap-3">
                      {currentTab.icon}
                      {currentTab.label}
                    </h1>
                    <p className="text-sm text-gray-500 mt-1">
                      {currentTab.description}
                    </p>
                  </>
                );
              })()}
            </div>

            {/* Tab Content */}
            {isLoading && activeTab === "overview" ? (
              <div className="space-y-6 animate-pulse">
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                  {[1, 2, 3, 4].map((i) => (
                    <div key={i} className="h-24 bg-gray-100 rounded-lg" />
                  ))}
                </div>
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                  <div className="lg:col-span-2 h-80 bg-gray-100 rounded-lg" />
                  <div className="h-80 bg-gray-100 rounded-lg" />
                </div>
              </div>
            ) : (
              renderTabContent()
            )}
          </div>
        </main>
      </div>
    </div>
  );
}

// ============================================
// ANALYTICS TAB
// ============================================

interface AnalyticsTabProps {
  dashboardData?: ControlTowerDashboardData;
}

function AnalyticsTab({ dashboardData }: AnalyticsTabProps) {
  const predictions = dashboardData?.recentPredictions || [];
  const kpis = dashboardData?.kpis;

  return (
    <div className="space-y-6">
      {/* Predictive Insights */}
      <div className="bg-white border rounded-lg p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
          <Zap className="w-5 h-5 text-purple-600" />
          AI Predictive Insights
        </h2>
        {predictions.length === 0 ? (
          <div className="text-center py-12">
            <Zap className="w-12 h-12 text-gray-300 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">
              No Predictions Available
            </h3>
            <p className="text-gray-500 mb-4">
              Run predictive analysis to generate insights
            </p>
            <button className="px-4 py-2 bg-purple-600 text-white rounded-lg text-sm font-medium hover:bg-purple-700">
              Generate Predictions
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {predictions.slice(0, 6).map((prediction) => (
              <div
                key={prediction.id}
                className="p-4 bg-gray-50 rounded-lg border border-gray-200"
              >
                <div className="flex items-start justify-between mb-2">
                  <span
                    className={`px-2 py-1 text-xs font-medium rounded-full ${
                      prediction.confidence > 0.8
                        ? "bg-green-100 text-green-800"
                        : prediction.confidence > 0.6
                          ? "bg-yellow-100 text-yellow-800"
                          : "bg-red-100 text-red-800"
                    }`}
                  >
                    {Math.round(prediction.confidence * 100)}% confidence
                  </span>
                  <span className="text-xs text-gray-500">
                    {prediction.type.replace(/_/g, " ")}
                  </span>
                </div>
                <p className="font-medium text-gray-900 mb-2">
                  {prediction.prediction}
                </p>
                <div className="space-y-1 text-xs text-gray-600 mb-3">
                  {prediction.factors.slice(0, 2).map((factor, i) => (
                    <div key={i} className="flex items-center gap-1">
                      <span className="w-1.5 h-1.5 rounded-full bg-gray-400" />
                      <span>
                        {factor.name}: {factor.value}
                      </span>
                    </div>
                  ))}
                </div>
                <div className="flex flex-wrap gap-1">
                  {prediction.recommendedActions
                    .slice(0, 2)
                    .map((action, i) => (
                      <span
                        key={i}
                        className="px-2 py-1 text-xs bg-blue-50 text-blue-700 rounded"
                      >
                        {action}
                      </span>
                    ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Performance Trends */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border rounded-lg p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">
            Performance Trends
          </h2>
          <div className="space-y-4">
            <TrendChart
              label="On-Time Delivery Rate"
              value={`${kpis?.shipments?.onTimeDeliveryRate || 0}%`}
              trend={2.3}
              color="green"
            />
            <TrendChart
              label="Fleet Utilization"
              value={`${kpis?.performance?.fleetUtilization || 0}%`}
              trend={-1.1}
              color="blue"
            />
            <TrendChart
              label="Exception Rate"
              value={`${kpis?.performance?.exceptionRate || 0}/100 trips`}
              trend={-0.5}
              color="red"
            />
            <TrendChart
              label="Avg Resolution Time"
              value={`${kpis?.exceptions?.avgResolutionTime || 0}h`}
              trend={-15}
              color="purple"
            />
          </div>
        </div>

        <div className="bg-white border rounded-lg p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">
            Exception Analysis
          </h2>
          <div className="space-y-3">
            {Object.entries(kpis?.exceptions?.byType || {}).map(
              ([type, count]) => (
                <div
                  key={type}
                  className="flex items-center justify-between p-3 bg-gray-50 rounded-lg"
                >
                  <div className="flex items-center gap-3">
                    <div className="w-2 h-2 rounded-full bg-red-500" />
                    <span className="text-sm capitalize">
                      {type.replace(/_/g, " ")}
                    </span>
                  </div>
                  <div className="flex items-center gap-4">
                    <span className="font-medium text-gray-900">{count}</span>
                    <div className="w-32 h-2 bg-gray-200 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-red-500"
                        style={{
                          width: `${(count / Math.max(...Object.values(kpis?.exceptions?.byType || { 1: 1 }))) * 100}%`,
                        }}
                      />
                    </div>
                  </div>
                </div>
              ),
            )}
          </div>
        </div>
      </div>

      {/* Model Performance */}
      <div className="bg-white border rounded-lg p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">
          Prediction Model Performance
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="text-left text-xs font-medium text-gray-500 uppercase tracking-wider border-b">
                <th className="pb-3">Model</th>
                <th className="pb-3">Type</th>
                <th className="pb-3">Accuracy</th>
                <th className="pb-3">Last Trained</th>
                <th className="pb-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {[
                {
                  name: "Delay Risk Predictor",
                  type: "Delay Risk",
                  accuracy: "82%",
                  trained: "2024-01-15",
                  status: "Active",
                },
                {
                  name: "Breakdown Risk Predictor",
                  type: "Breakdown Risk",
                  accuracy: "78%",
                  trained: "2024-01-10",
                  status: "Active",
                },
                {
                  name: "Maintenance Scheduler",
                  type: "Maintenance Due",
                  accuracy: "85%",
                  trained: "2024-01-12",
                  status: "Active",
                },
                {
                  name: "Fuel Shortage Predictor",
                  type: "Fuel Shortage",
                  accuracy: "91%",
                  trained: "2024-01-08",
                  status: "Active",
                },
                {
                  name: "Driver Fatigue Predictor",
                  type: "Driver Fatigue",
                  accuracy: "75%",
                  trained: "2024-01-05",
                  status: "Training",
                },
                {
                  name: "SLA Breach Predictor",
                  type: "SLA Breach",
                  accuracy: "86%",
                  trained: "2024-01-16",
                  status: "Active",
                },
              ].map((model, i) => (
                <tr key={i} className="hover:bg-gray-50">
                  <td className="py-3 text-sm text-gray-900">{model.name}</td>
                  <td className="py-3 text-sm text-gray-500">{model.type}</td>
                  <td className="py-3 text-sm font-medium text-gray-900">
                    {model.accuracy}
                  </td>
                  <td className="py-3 text-sm text-gray-500">
                    {model.trained}
                  </td>
                  <td className="py-3">
                    <span
                      className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${
                        model.status === "Active"
                          ? "bg-green-100 text-green-800"
                          : "bg-yellow-100 text-yellow-800"
                      }`}
                    >
                      {model.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function TrendChart({
  label,
  value,
  trend,
  color,
}: {
  label: string;
  value: string;
  trend: number;
  color: string;
}) {
  const colorClasses = {
    green: "text-green-600",
    blue: "text-blue-600",
    red: "text-red-600",
    purple: "text-purple-600",
  };

  return (
    <div className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
      <div>
        <p className="text-xs text-gray-500">{label}</p>
        <p className="text-xl font-bold text-gray-900">{value}</p>
      </div>
      <div className="flex items-center gap-1">
        <span
          className={`text-sm font-medium ${colorClasses[color as keyof typeof colorClasses]}`}
        >
          {trend > 0 ? "↑" : "↓"} {Math.abs(trend)}%
        </span>
      </div>
    </div>
  );
}

// ============================================
// SETTINGS TAB
// ============================================

function SettingsTab() {
  return (
    <div className="space-y-6 max-w-3xl">
      <div className="bg-white border rounded-lg p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">
          Detection Rules
        </h2>
        <p className="text-sm text-gray-500 mb-4">
          Configure automated exception detection rules
        </p>
        <div className="space-y-3">
          {[
            {
              name: "Vehicle Offline Detection",
              enabled: true,
              desc: "Alert when vehicle GPS stops updating for 15+ minutes",
            },
            {
              name: "Shipment Delay Detection",
              enabled: true,
              desc: "Detect shipments past due delivery time",
            },
            {
              name: "Excessive Idle Detection",
              enabled: true,
              desc: "Flag vehicles idle >2 hours during trips",
            },
            {
              name: "Route Deviation Detection",
              enabled: false,
              desc: "Alert when vehicle deviates >500m from planned route",
            },
            {
              name: "Geofence Breach Detection",
              enabled: false,
              desc: "Detect unauthorized entry/exit from geofenced areas",
            },
            {
              name: "Driver Hours Violation",
              enabled: false,
              desc: "Monitor driver compliance with hour limits",
            },
          ].map((rule, i) => (
            <div
              key={i}
              className="flex items-center justify-between p-3 bg-gray-50 rounded-lg"
            >
              <div>
                <p className="font-medium text-gray-900">{rule.name}</p>
                <p className="text-sm text-gray-500">{rule.desc}</p>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  defaultChecked={rule.enabled}
                  className="sr-only peer"
                />
                <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-blue-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
              </label>
            </div>
          ))}
        </div>
      </div>

      <div className="bg-white border rounded-lg p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">
          Alert Thresholds
        </h2>
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Delay Alert Threshold (minutes)
            </label>
            <input
              type="number"
              defaultValue={30}
              className="w-32 px-3 py-2 border rounded-lg text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Idle Alert Threshold (hours)
            </label>
            <input
              type="number"
              defaultValue={2}
              step={0.5}
              className="w-32 px-3 py-2 border rounded-lg text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Fuel Low Threshold (%)
            </label>
            <input
              type="number"
              defaultValue={20}
              className="w-32 px-3 py-2 border rounded-lg text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Speeding Alert Threshold (km/h over limit)
            </label>
            <input
              type="number"
              defaultValue={10}
              className="w-32 px-3 py-2 border rounded-lg text-sm"
            />
          </div>
        </div>
      </div>

      <div className="bg-white border rounded-lg p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">
          Notification Channels
        </h2>
        <div className="space-y-3">
          {[
            {
              name: "In-App Notifications",
              enabled: true,
              desc: "Show alerts in the Control Tower UI",
            },
            {
              name: "Email Notifications",
              enabled: false,
              desc: "Send critical alerts via email",
            },
            {
              name: "SMS Notifications",
              enabled: false,
              desc: "Send critical alerts via SMS",
            },
            {
              name: "WhatsApp Notifications",
              enabled: false,
              desc: "Send critical alerts via WhatsApp",
            },
            {
              name: "Slack Integration",
              enabled: false,
              desc: "Post alerts to Slack channels",
            },
            {
              name: "Webhook Notifications",
              enabled: false,
              desc: "Send alerts to custom webhook endpoints",
            },
          ].map((channel, i) => (
            <div
              key={i}
              className="flex items-center justify-between p-3 bg-gray-50 rounded-lg"
            >
              <div>
                <p className="font-medium text-gray-900">{channel.name}</p>
                <p className="text-sm text-gray-500">{channel.desc}</p>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  defaultChecked={channel.enabled}
                  className="sr-only peer"
                />
                <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-blue-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
              </label>
            </div>
          ))}
        </div>
      </div>

      <div className="bg-white border rounded-lg p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">
          Data Retention
        </h2>
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Vehicle Location History
            </label>
            <select className="w-48 px-3 py-2 border rounded-lg text-sm">
              <option value="30">30 days</option>
              <option value="90" selected>
                90 days
              </option>
              <option value="180">180 days</option>
              <option value="365">1 year</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Exception Records
            </label>
            <select className="w-48 px-3 py-2 border rounded-lg text-sm">
              <option value="365" selected>
                1 year
              </option>
              <option value="730">2 years</option>
              <option value="1095">3 years</option>
              <option value="2555">7 years</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Alert History
            </label>
            <select className="w-48 px-3 py-2 border rounded-lg text-sm">
              <option value="90">90 days</option>
              <option value="180" selected>
                180 days
              </option>
              <option value="365">1 year</option>
            </select>
          </div>
        </div>
      </div>
    </div>
  );
}
