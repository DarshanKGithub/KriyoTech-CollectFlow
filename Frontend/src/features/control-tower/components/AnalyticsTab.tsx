"use client";

import { useState, useEffect } from "react";
import {
  usePredictions,
  useGeneratePrediction,
} from "@/features/control-tower/hooks";
import type { Prediction, PredictionType, ControlTowerFilters } from "../types";
import {
  predictionModels,
  predictionEngine,
  PredictionModel,
} from "../utils/predictiveAnalytics";
import {
  Zap,
  Brain,
  RefreshCw,
  Loader2,
  BarChart2,
  TrendingUp,
  TrendingDown,
  AlertTriangle,
  CheckCircle,
  Clock,
  ExternalLink,
  Settings,
  Play,
  Pause,
} from "lucide-react";
import { format } from "date-fns";

// ============================================
// ANALYTICS DASHBOARD COMPONENT
// ============================================

export function AnalyticsDashboard() {
  const [filters, setFilters] = useState<ControlTowerFilters>({});
  const [selectedModel, setSelectedModel] = useState<PredictionModel | null>(
    null,
  );
  const [isGenerating, setIsGenerating] = useState(false);
  const [generationProgress, setGenerationProgress] = useState(0);

  const {
    data: predictions = [],
    isLoading,
    refetch,
  } = usePredictions(filters);
  const generateMutation = useGeneratePrediction();

  const activePredictions = predictions.filter(
    (p) => !p.validUntil || new Date(p.validUntil) > new Date(),
  );

  const criticalPredictions = activePredictions.filter(
    (p) => p.confidence > 0.8 && p.type !== "capacity_shortage",
  );
  const highConfidencePredictions = activePredictions.filter(
    (p) => p.confidence > 0.7,
  );
  const byType = activePredictions.reduce(
    (acc, p) => {
      acc[p.type] = (acc[p.type] || 0) + 1;
      return acc;
    },
    {} as Record<PredictionType, number>,
  );

  const handleGenerateAll = async () => {
    setIsGenerating(true);
    setGenerationProgress(0);

    // In real implementation, this would call the prediction engine
    // For now, simulate progress
    const steps = 10;
    for (let i = 0; i <= steps; i++) {
      setGenerationProgress((i / steps) * 100);
      await new Promise((r) => setTimeout(r, 200));
    }

    // Trigger actual generation
    generateMutation.mutate({
      targetId: "fleet",
      targetType: "route",
      type: "capacity_shortage",
    });

    setTimeout(() => {
      setIsGenerating(false);
      refetch();
    }, 1000);
  };

  const handleGenerateSingle = (model: PredictionModel) => {
    setSelectedModel(model);
    generateMutation.mutate({
      targetId: "fleet",
      targetType: "route",
      type: model.type,
    });
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
            <Brain className="w-6 h-6 text-purple-600" />
            Predictive Analytics
          </h1>
          <p className="text-sm text-gray-500 mt-1">
            AI-powered insights for proactive operations
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={handleGenerateAll}
            disabled={isGenerating || isLoading}
            className="px-4 py-2 bg-purple-600 text-white rounded-lg text-sm font-medium hover:bg-purple-700 disabled:opacity-50 flex items-center gap-2"
          >
            {isGenerating ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Generating... {generationProgress}%
              </>
            ) : (
              <>
                <Zap className="w-4 h-4" />
                Generate Predictions
              </>
            )}
          </button>
          <button
            onClick={() => refetch()}
            disabled={isLoading}
            className="px-3 py-2 border rounded-lg text-sm hover:bg-gray-50"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Progress Bar */}
      {isGenerating && (
        <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
          <div
            className="h-full bg-purple-600 rounded-full transition-all duration-300"
            style={{ width: `${generationProgress}%` }}
          />
        </div>
      )}

      {/* Summary Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Active Predictions"
          value={activePredictions.length}
          icon={<Zap className="w-6 h-6" />}
          color="purple"
          trend={activePredictions.length > 0 ? "+12%" : undefined}
        />
        <StatCard
          title="High Confidence"
          value={highConfidencePredictions.length}
          icon={<CheckCircle className="w-6 h-6" />}
          color="green"
        />
        <StatCard
          title="Critical Alerts"
          value={criticalPredictions.length}
          icon={<AlertTriangle className="w-6 h-6" />}
          color="red"
        />
        <StatCard
          title="Model Accuracy"
          value={`${Math.round((predictionModels.filter((m) => m.isActive).reduce((sum, m) => sum + (m.accuracy || 0), 0) / predictionModels.filter((m) => m.isActive).length) * 100)}%`}
          icon={<BarChart2 className="w-6 h-6" />}
          color="blue"
        />
      </div>

      {/* Model Selector & Quick Actions */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Available Models */}
        <div className="lg:col-span-1 bg-white border rounded-lg p-4">
          <h2 className="font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <Settings className="w-5 h-5" />
            Prediction Models
          </h2>
          <div className="space-y-2">
            {predictionModels
              .filter((m) => m.isActive)
              .map((model) => (
                <ModelCard
                  key={model.id}
                  model={model}
                  isSelected={selectedModel?.id === model.id}
                  onSelect={() => setSelectedModel(model)}
                  onRun={() => handleGenerateSingle(model)}
                  isRunning={isGenerating}
                />
              ))}
          </div>
        </div>

        {/* Predictions List */}
        <div className="lg:col-span-2 bg-white border rounded-lg">
          <div className="p-4 border-b flex items-center justify-between">
            <h2 className="font-semibold text-gray-900">Recent Predictions</h2>
            <div className="flex items-center gap-2">
              <select
                value={filters.predictionTypes?.join(",") || ""}
                onChange={(e) =>
                  setFilters({
                    ...filters,
                    predictionTypes: e.target.value
                      ? (e.target.value.split(",") as PredictionType[])
                      : undefined,
                  })
                }
                className="px-3 py-1.5 border rounded-lg text-sm"
              >
                <option value="">All Types</option>
                {Object.entries(byType).map(([type, count]) => (
                  <option key={type} value={type}>
                    {type.replace(/_/g, " ")} ({count})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="divide-y">
            {isLoading ? (
              <div className="p-8 text-center">
                <Loader2 className="w-8 h-8 animate-spin mx-auto text-purple-600 mb-2" />
                <p className="text-gray-500">Loading predictions...</p>
              </div>
            ) : activePredictions.length === 0 ? (
              <div className="p-8 text-center">
                <Brain className="w-12 h-12 text-gray-300 mx-auto mb-4" />
                <h3 className="text-lg font-medium text-gray-900 mb-2">
                  No Predictions Yet
                </h3>
                <p className="text-gray-500 mb-4">
                  Generate predictions to see AI insights here
                </p>
                <button
                  onClick={handleGenerateAll}
                  disabled={isGenerating}
                  className="px-4 py-2 bg-purple-600 text-white rounded-lg text-sm font-medium hover:bg-purple-700"
                >
                  Generate First Predictions
                </button>
              </div>
            ) : (
              activePredictions
                .slice(0, 20)
                .map((prediction) => (
                  <PredictionCard key={prediction.id} prediction={prediction} />
                ))
            )}
          </div>
        </div>
      </div>

      {/* Model Performance */}
      <div className="bg-white border rounded-lg p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">
          Model Performance & Status
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="text-left text-xs font-medium text-gray-500 uppercase tracking-wider border-b">
                <th className="pb-3">Model</th>
                <th className="pb-3">Type</th>
                <th className="pb-3">Accuracy</th>
                <th className="pb-3">Version</th>
                <th className="pb-3">Last Trained</th>
                <th className="pb-3">Status</th>
                <th className="pb-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {predictionModels.map((model) => (
                <tr key={model.id} className="hover:bg-gray-50">
                  <td className="py-3">
                    <div className="font-medium text-gray-900">
                      {model.name}
                    </div>
                    <div className="text-xs text-gray-500 max-w-xs truncate">
                      {model.description}
                    </div>
                  </td>
                  <td className="py-3 text-sm text-gray-500">
                    {model.type.replace(/_/g, " ")}
                  </td>
                  <td className="py-3">
                    <span
                      className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${
                        (model.accuracy || 0) > 0.85
                          ? "bg-green-100 text-green-800"
                          : (model.accuracy || 0) > 0.75
                            ? "bg-yellow-100 text-yellow-800"
                            : "bg-red-100 text-red-800"
                      }`}
                    >
                      {Math.round((model.accuracy || 0) * 100)}%
                    </span>
                  </td>
                  <td className="py-3 text-sm text-gray-500">
                    {model.version}
                  </td>
                  <td className="py-3 text-sm text-gray-500">
                    {model.lastTrained || "Never"}
                  </td>
                  <td className="py-3">
                    <span
                      className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${
                        model.isActive
                          ? "bg-green-100 text-green-800"
                          : "bg-gray-100 text-gray-800"
                      }`}
                    >
                      {model.isActive ? (
                        <CheckCircle className="w-3 h-3 mr-1" />
                      ) : (
                        <Pause className="w-3 h-3 mr-1" />
                      )}
                      {model.isActive ? "Active" : "Inactive"}
                    </span>
                  </td>
                  <td className="py-3">
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => handleGenerateSingle(model)}
                        disabled={isGenerating}
                        className="p-1.5 text-purple-600 hover:bg-purple-50 rounded title='Run Prediction'"
                      >
                        <Play className="w-4 h-4" />
                      </button>
                      <button className="p-1.5 text-gray-500 hover:bg-gray-100 rounded title='View Details'">
                        <ExternalLink className="w-4 h-4" />
                      </button>
                      <button className="p-1.5 text-gray-500 hover:bg-gray-100 rounded title='Configure'">
                        <Settings className="w-4 h-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Prediction Type Distribution */}
      <div className="bg-white border rounded-lg p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">
          Prediction Distribution by Type
        </h2>
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4">
          {Object.entries(byType).map(([type, count]) => (
            <div key={type} className="p-4 bg-gray-50 rounded-lg text-center">
              <div className="text-3xl font-bold text-purple-600 mb-1">
                {count}
              </div>
              <div className="text-sm text-gray-500 capitalize">
                {type.replace(/_/g, " ")}
              </div>
              <div className="mt-2 h-2 bg-gray-200 rounded-full overflow-hidden">
                <div
                  className="h-full bg-purple-500 rounded-full"
                  style={{
                    width: `${(count / Math.max(...Object.values(byType))) * 100}%`,
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// ============================================
// STAT CARD
// ============================================

interface StatCardProps {
  title: string;
  value: number | string;
  icon: React.ReactNode;
  color: "purple" | "green" | "red" | "blue" | "yellow";
  trend?: string;
}

function StatCard({ title, value, icon, color, trend }: StatCardProps) {
  const colorClasses = {
    purple: "bg-purple-50 text-purple-800 border-purple-200",
    green: "bg-green-50 text-green-800 border-green-200",
    red: "bg-red-50 text-red-800 border-red-200",
    blue: "bg-blue-50 text-blue-800 border-blue-200",
    yellow: "bg-yellow-50 text-yellow-800 border-yellow-200",
  };

  return (
    <div className={`p-4 border rounded-lg ${colorClasses[color]}`}>
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm font-medium opacity-80">{title}</p>
          <p className="text-2xl font-bold mt-1">{value}</p>
          {trend && (
            <div className="flex items-center gap-1 mt-2 text-xs">
              <TrendingUp className="w-3 h-3 text-green-600" />
              <span className="text-green-600 font-medium">{trend}</span>
              <span className="opacity-70">vs last period</span>
            </div>
          )}
        </div>
        <div className="p-2 bg-white/50 rounded-lg">{icon}</div>
      </div>
    </div>
  );
}

// ============================================
// MODEL CARD
// ============================================

interface ModelCardProps {
  model: PredictionModel;
  isSelected: boolean;
  onSelect: () => void;
  onRun: () => void;
  isRunning: boolean;
}

function ModelCard({
  model,
  isSelected,
  onSelect,
  onRun,
  isRunning,
}: ModelCardProps) {
  const accuracy = model.accuracy || 0;

  return (
    <button
      onClick={onSelect}
      className={`w-full p-3 rounded-lg text-left transition-all ${
        isSelected
          ? "bg-purple-50 border-2 border-purple-500"
          : "bg-gray-50 border border-gray-200 hover:border-purple-300"
      }`}
    >
      <div className="flex items-start justify-between mb-2">
        <div className="flex-1">
          <p className="font-medium text-gray-900 text-sm">{model.name}</p>
          <p className="text-xs text-gray-500 truncate">
            {model.type.replace(/_/g, " ")}
          </p>
        </div>
        {isSelected && (
          <CheckCircle className="w-4 h-4 text-purple-600 flex-shrink-0" />
        )}
      </div>
      <div className="flex items-center justify-between">
        <span
          className={`text-xs font-medium px-2 py-0.5 rounded-full ${
            accuracy > 0.85
              ? "bg-green-100 text-green-800"
              : accuracy > 0.75
                ? "bg-yellow-100 text-yellow-800"
                : "bg-red-100 text-red-800"
          }`}
        >
          {Math.round(accuracy * 100)}%
        </span>
        <span className="text-xs text-gray-500">v{model.version}</span>
      </div>
      <button
        onClick={(e) => {
          e.stopPropagation();
          onRun();
        }}
        disabled={isRunning}
        className="mt-2 w-full px-3 py-1.5 text-xs font-medium rounded-lg transition-colors ${
          isRunning 
            ? 'bg-gray-200 text-gray-500 cursor-not-allowed' 
            : 'bg-purple-600 text-white hover:bg-purple-700'
        }"
      >
        {isRunning ? "Generating..." : "Run Prediction"}
      </button>
    </button>
  );
}

// ============================================
// PREDICTION CARD
// ============================================

function PredictionCard({ prediction }: { prediction: Prediction }) {
  const isHighConfidence = prediction.confidence > 0.8;
  const isCritical =
    prediction.confidence > 0.8 &&
    ["delay_risk", "breakdown_risk", "sla_breach", "driver_fatigue"].includes(
      prediction.type,
    );

  return (
    <div
      className={`p-4 hover:bg-gray-50 transition-colors border-l-4 ${isCritical ? "border-red-500" : isHighConfidence ? "border-green-500" : "border-gray-300"}`}
    >
      <div className="flex items-start justify-between">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <span
              className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${
                isCritical
                  ? "bg-red-100 text-red-800"
                  : isHighConfidence
                    ? "bg-green-100 text-green-800"
                    : "bg-blue-100 text-blue-800"
              }`}
            >
              {Math.round(prediction.confidence * 100)}% confidence
            </span>
            <span className="text-xs text-gray-500 bg-gray-100 px-2 py-0.5 rounded">
              {prediction.type.replace(/_/g, " ")}
            </span>
            {isCritical && (
              <span className="text-xs font-medium px-2 py-0.5 bg-red-100 text-red-800 rounded animate-pulse">
                CRITICAL
              </span>
            )}
          </div>
          <p className="font-medium text-gray-900 mb-1">
            {prediction.prediction}
          </p>
          <p className="text-xs text-gray-500">
            Target: {prediction.targetType} {prediction.targetId.slice(0, 8)}...
          </p>
        </div>
        <div className="flex items-center gap-1 ml-4">
          <button
            className="p-1.5 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded"
            title="View Details"
          >
            <ExternalLink className="w-4 h-4" />
          </button>
        </div>
      </div>

      {prediction.factors.length > 0 && (
        <div className="mt-3 pt-3 border-t flex flex-wrap gap-2">
          {prediction.factors.slice(0, 3).map((factor, i) => (
            <span
              key={i}
              className="px-2 py-1 text-xs bg-gray-100 text-gray-700 rounded flex items-center gap-1"
            >
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  factor.impact === "high"
                    ? "bg-red-500"
                    : factor.impact === "medium"
                      ? "bg-yellow-500"
                      : "bg-blue-500"
                }`}
              />
              {factor.name}
            </span>
          ))}
        </div>
      )}

      {prediction.recommendedActions.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1">
          {prediction.recommendedActions.slice(0, 2).map((action, i) => (
            <button
              key={i}
              className="px-2 py-1 text-xs bg-blue-50 text-blue-700 rounded hover:bg-blue-100"
            >
              {action}
            </button>
          ))}
        </div>
      )}

      <div className="mt-3 flex items-center justify-between text-xs text-gray-500">
        <span>
          Generated: {format(new Date(prediction.predictedAt), "MMM d, HH:mm")}
        </span>
        <span>Model: {prediction.metadata?.modelId || "Unknown"}</span>
      </div>
    </div>
  );
}
