import { apiClient } from "@/lib/api/client";
import type {
  VehicleLocation,
  Shipment,
  ShipmentException,
  Alert,
  ActionItem,
  Geofence,
  GeofenceEvent,
  DetentionEvent,
  RouteDeviation,
  ControlTowerKPIs,
  Prediction,
  ControlTowerDashboardData,
  ControlTowerFilters,
  PaginatedResponse,
  ApiResponse,
  GPSLocation,
} from "../types";

// ============================================
// API SERVICE FOR CONTROL TOWER
// ============================================

const BASE_PATH = "/control-tower";

export const controlTowerApi = {
  // ============================================
  // DASHBOARD & OVERVIEW
  // ============================================

  async getDashboardData(
    filters?: ControlTowerFilters,
  ): Promise<ControlTowerDashboardData> {
    const params = new URLSearchParams();
    if (filters?.dateRange) {
      params.append("startDate", filters.dateRange.start);
      params.append("endDate", filters.dateRange.end);
    }
    if (filters?.vehicleIds?.length)
      params.append("vehicleIds", filters.vehicleIds.join(","));
    if (filters?.driverIds?.length)
      params.append("driverIds", filters.driverIds.join(","));
    if (filters?.branchIds?.length)
      params.append("branchIds", filters.branchIds.join(","));
    if (filters?.statuses?.length)
      params.append("statuses", filters.statuses.join(","));
    if (filters?.shipmentStatuses?.length)
      params.append("shipmentStatuses", filters.shipmentStatuses.join(","));
    if (filters?.exceptionSeverities?.length)
      params.append(
        "exceptionSeverities",
        filters.exceptionSeverities.join(","),
      );
    if (filters?.alertSeverities?.length)
      params.append("alertSeverities", filters.alertSeverities.join(","));

    return apiClient.get(`${BASE_PATH}/dashboard?${params.toString()}`);
  },

  async getKPIs(filters?: ControlTowerFilters): Promise<ControlTowerKPIs> {
    const params = new URLSearchParams();
    if (filters?.dateRange) {
      params.append("startDate", filters.dateRange.start);
      params.append("endDate", filters.dateRange.end);
    }
    return apiClient.get(`${BASE_PATH}/kpis?${params.toString()}`);
  },

  // ============================================
  // LIVE FLEET TRACKING
  // ============================================

  async getVehicleLocations(
    filters?: ControlTowerFilters,
  ): Promise<VehicleLocation[]> {
    const params = new URLSearchParams();
    if (filters?.vehicleIds?.length)
      params.append("vehicleIds", filters.vehicleIds.join(","));
    if (filters?.driverIds?.length)
      params.append("driverIds", filters.driverIds.join(","));
    if (filters?.branchIds?.length)
      params.append("branchIds", filters.branchIds.join(","));
    if (filters?.statuses?.length)
      params.append("statuses", filters.statuses.join(","));
    return apiClient.get(
      `${BASE_PATH}/vehicles/locations?${params.toString()}`,
    );
  },

  async getVehicleLocation(vehicleId: string): Promise<VehicleLocation> {
    return apiClient.get(`${BASE_PATH}/vehicles/${vehicleId}/location`);
  },

  async getVehicleLocationHistory(
    vehicleId: string,
    startDate: string,
    endDate: string,
  ): Promise<GPSLocation[]> {
    return apiClient.get(
      `${BASE_PATH}/vehicles/${vehicleId}/location-history?start=${startDate}&end=${endDate}`,
    );
  },

  async updateVehicleLocation(
    vehicleId: string,
    location: GPSLocation,
  ): Promise<VehicleLocation> {
    return apiClient.post(
      `${BASE_PATH}/vehicles/${vehicleId}/location`,
      location,
    );
  },

  async getVehiclesNearLocation(
    latitude: number,
    longitude: number,
    radiusKm: number = 10,
  ): Promise<VehicleLocation[]> {
    return apiClient.get(
      `${BASE_PATH}/vehicles/nearby?lat=${latitude}&lng=${longitude}&radius=${radiusKm}`,
    );
  },

  // ============================================
  // SHIPMENT VISIBILITY
  // ============================================

  async getShipments(
    filters?: ControlTowerFilters & { page?: number; limit?: number },
  ): Promise<PaginatedResponse<Shipment>> {
    const params = new URLSearchParams();
    if (filters?.dateRange) {
      params.append("startDate", filters.dateRange.start);
      params.append("endDate", filters.dateRange.end);
    }
    if (filters?.vehicleIds?.length)
      params.append("vehicleIds", filters.vehicleIds.join(","));
    if (filters?.driverIds?.length)
      params.append("driverIds", filters.driverIds.join(","));
    if (filters?.branchIds?.length)
      params.append("branchIds", filters.branchIds.join(","));
    if (filters?.shipmentStatuses?.length)
      params.append("statuses", filters.shipmentStatuses.join(","));
    if (filters?.page) params.append("page", filters.page.toString());
    if (filters?.limit) params.append("limit", filters.limit.toString());
    return apiClient.get(`${BASE_PATH}/shipments?${params.toString()}`);
  },

  async getShipment(id: string): Promise<Shipment> {
    return apiClient.get(`${BASE_PATH}/shipments/${id}`);
  },

  async getShipmentTracking(
    id: string,
  ): Promise<{ shipment: Shipment; locationHistory: GPSLocation[] }> {
    return apiClient.get(`${BASE_PATH}/shipments/${id}/tracking`);
  },

  async updateShipmentETA(shipmentId: string, eta: string): Promise<Shipment> {
    return apiClient.patch(`${BASE_PATH}/shipments/${shipmentId}/eta`, { eta });
  },

  // ============================================
  // EXCEPTION MANAGEMENT
  // ============================================

  async getExceptions(
    filters?: ControlTowerFilters & { page?: number; limit?: number },
  ): Promise<PaginatedResponse<ShipmentException>> {
    const params = new URLSearchParams();
    if (filters?.dateRange) {
      params.append("startDate", filters.dateRange.start);
      params.append("endDate", filters.dateRange.end);
    }
    if (filters?.vehicleIds?.length)
      params.append("vehicleIds", filters.vehicleIds.join(","));
    if (filters?.exceptionSeverities?.length)
      params.append("severities", filters.exceptionSeverities.join(","));
    if (filters?.page) params.append("page", filters.page.toString());
    if (filters?.limit) params.append("limit", filters.limit.toString());
    return apiClient.get(`${BASE_PATH}/exceptions?${params.toString()}`);
  },

  async getException(id: string): Promise<ShipmentException> {
    return apiClient.get(`${BASE_PATH}/exceptions/${id}`);
  },

  async createException(
    exception: Omit<ShipmentException, "id" | "detectedAt" | "status">,
  ): Promise<ShipmentException> {
    return apiClient.post(`${BASE_PATH}/exceptions`, exception);
  },

  async updateException(
    id: string,
    updates: Partial<ShipmentException>,
  ): Promise<ShipmentException> {
    return apiClient.patch(`${BASE_PATH}/exceptions/${id}`, updates);
  },

  async acknowledgeException(
    id: string,
    userId: string,
  ): Promise<ShipmentException> {
    return apiClient.post(`${BASE_PATH}/exceptions/${id}/acknowledge`, {
      userId,
    });
  },

  async resolveException(
    id: string,
    resolution: string,
    userId: string,
  ): Promise<ShipmentException> {
    return apiClient.post(`${BASE_PATH}/exceptions/${id}/resolve`, {
      resolution,
      userId,
    });
  },

  async escalateException(
    id: string,
    escalatedTo: string,
    reason: string,
  ): Promise<ShipmentException> {
    return apiClient.post(`${BASE_PATH}/exceptions/${id}/escalate`, {
      escalatedTo,
      reason,
    });
  },

  // ============================================
  // ALERT MANAGEMENT
  // ============================================

  async getAlerts(
    filters?: ControlTowerFilters & {
      page?: number;
      limit?: number;
      unreadOnly?: boolean;
    },
  ): Promise<PaginatedResponse<Alert>> {
    const params = new URLSearchParams();
    if (filters?.dateRange) {
      params.append("startDate", filters.dateRange.start);
      params.append("endDate", filters.dateRange.end);
    }
    if (filters?.vehicleIds?.length)
      params.append("vehicleIds", filters.vehicleIds.join(","));
    if (filters?.alertSeverities?.length)
      params.append("severities", filters.alertSeverities.join(","));
    if (filters?.unreadOnly) params.append("unreadOnly", "true");
    if (filters?.page) params.append("page", filters.page.toString());
    if (filters?.limit) params.append("limit", filters.limit.toString());
    return apiClient.get(`${BASE_PATH}/alerts?${params.toString()}`);
  },

  async getAlert(id: string): Promise<Alert> {
    return apiClient.get(`${BASE_PATH}/alerts/${id}`);
  },

  async acknowledgeAlert(id: string, userId: string): Promise<Alert> {
    return apiClient.post(`${BASE_PATH}/alerts/${id}/acknowledge`, { userId });
  },

  async dismissAlert(id: string, userId: string): Promise<Alert> {
    return apiClient.post(`${BASE_PATH}/alerts/${id}/dismiss`, { userId });
  },

  async markAlertAsRead(id: string): Promise<Alert> {
    return apiClient.post(`${BASE_PATH}/alerts/${id}/read`, {});
  },

  async bulkAcknowledgeAlerts(
    alertIds: string[],
    userId: string,
  ): Promise<Alert[]> {
    return apiClient.post(`${BASE_PATH}/alerts/bulk-acknowledge`, {
      alertIds,
      userId,
    });
  },

  // ============================================
  // ACTION MANAGEMENT
  // ============================================

  async getActions(
    filters?: ControlTowerFilters & {
      page?: number;
      limit?: number;
      status?: string[];
    },
  ): Promise<PaginatedResponse<ActionItem>> {
    const params = new URLSearchParams();
    if (filters?.dateRange) {
      params.append("startDate", filters.dateRange.start);
      params.append("endDate", filters.dateRange.end);
    }
    if (filters?.vehicleIds?.length)
      params.append("vehicleIds", filters.vehicleIds.join(","));
    if (filters?.status) params.append("status", filters.status.join(","));
    if (filters?.page) params.append("page", filters.page.toString());
    if (filters?.limit) params.append("limit", filters.limit.toString());
    return apiClient.get(`${BASE_PATH}/actions?${params.toString()}`);
  },

  async getAction(id: string): Promise<ActionItem> {
    return apiClient.get(`${BASE_PATH}/actions/${id}`);
  },

  async createAction(
    action: Omit<ActionItem, "id" | "createdAt" | "status" | "steps"> & {
      steps: Omit<ActionItem["steps"][0], "id" | "actionItemId" | "status">[];
    },
  ): Promise<ActionItem> {
    return apiClient.post(`${BASE_PATH}/actions`, action);
  },

  async updateAction(
    id: string,
    updates: Partial<ActionItem>,
  ): Promise<ActionItem> {
    return apiClient.patch(`${BASE_PATH}/actions/${id}`, updates);
  },

  async startAction(id: string, userId: string): Promise<ActionItem> {
    return apiClient.post(`${BASE_PATH}/actions/${id}/start`, { userId });
  },

  async completeAction(
    id: string,
    userId: string,
    result: string,
  ): Promise<ActionItem> {
    return apiClient.post(`${BASE_PATH}/actions/${id}/complete`, {
      userId,
      result,
    });
  },

  async completeActionStep(
    actionId: string,
    stepId: string,
    userId: string,
    result?: string,
  ): Promise<ActionItem> {
    return apiClient.post(
      `${BASE_PATH}/actions/${actionId}/steps/${stepId}/complete`,
      { userId, result },
    );
  },

  async cancelAction(
    id: string,
    userId: string,
    reason: string,
  ): Promise<ActionItem> {
    return apiClient.post(`${BASE_PATH}/actions/${id}/cancel`, {
      userId,
      reason,
    });
  },

  // ============================================
  // GEOFENCING
  // ============================================

  async getGeofences(): Promise<Geofence[]> {
    return apiClient.get(`${BASE_PATH}/geofences`);
  },

  async getGeofence(id: string): Promise<Geofence> {
    return apiClient.get(`${BASE_PATH}/geofences/${id}`);
  },

  async createGeofence(
    geofence: Omit<Geofence, "id" | "createdAt" | "updatedAt">,
  ): Promise<Geofence> {
    return apiClient.post(`${BASE_PATH}/geofences`, geofence);
  },

  async updateGeofence(
    id: string,
    updates: Partial<Geofence>,
  ): Promise<Geofence> {
    return apiClient.patch(`${BASE_PATH}/geofences/${id}`, updates);
  },

  async deleteGeofence(id: string): Promise<void> {
    return apiClient.delete(`${BASE_PATH}/geofences/${id}`);
  },

  async getGeofenceEvents(
    filters?: ControlTowerFilters & { page?: number; limit?: number },
  ): Promise<PaginatedResponse<GeofenceEvent>> {
    const params = new URLSearchParams();
    if (filters?.dateRange) {
      params.append("startDate", filters.dateRange.start);
      params.append("endDate", filters.dateRange.end);
    }
    if (filters?.vehicleIds?.length)
      params.append("vehicleIds", filters.vehicleIds.join(","));
    if (filters?.page) params.append("page", filters.page.toString());
    if (filters?.limit) params.append("limit", filters.limit.toString());
    return apiClient.get(`${BASE_PATH}/geofence-events?${params.toString()}`);
  },

  // ============================================
  // DETENTION MONITORING
  // ============================================

  async getDetentionEvents(
    filters?: ControlTowerFilters & { page?: number; limit?: number },
  ): Promise<PaginatedResponse<DetentionEvent>> {
    const params = new URLSearchParams();
    if (filters?.dateRange) {
      params.append("startDate", filters.dateRange.start);
      params.append("endDate", filters.dateRange.end);
    }
    if (filters?.vehicleIds?.length)
      params.append("vehicleIds", filters.vehicleIds.join(","));
    if (filters?.page) params.append("page", filters.page.toString());
    if (filters?.limit) params.append("limit", filters.limit.toString());
    return apiClient.get(`${BASE_PATH}/detention-events?${params.toString()}`);
  },

  async getActiveDetentionEvents(): Promise<DetentionEvent[]> {
    return apiClient.get(`${BASE_PATH}/detention-events/active`);
  },

  // ============================================
  // ROUTE MONITORING
  // ============================================

  async getRouteDeviations(
    filters?: ControlTowerFilters & { page?: number; limit?: number },
  ): Promise<PaginatedResponse<RouteDeviation>> {
    const params = new URLSearchParams();
    if (filters?.dateRange) {
      params.append("startDate", filters.dateRange.start);
      params.append("endDate", filters.dateRange.end);
    }
    if (filters?.vehicleIds?.length)
      params.append("vehicleIds", filters.vehicleIds.join(","));
    if (filters?.page) params.append("page", filters.page.toString());
    if (filters?.limit) params.append("limit", filters.limit.toString());
    return apiClient.get(`${BASE_PATH}/route-deviations?${params.toString()}`);
  },

  async getActiveRouteDeviations(): Promise<RouteDeviation[]> {
    return apiClient.get(`${BASE_PATH}/route-deviations/active`);
  },

  // ============================================
  // PREDICTIVE ANALYTICS
  // ============================================

  async getPredictions(
    filters?: ControlTowerFilters & { page?: number; limit?: number },
  ): Promise<PaginatedResponse<Prediction>> {
    const params = new URLSearchParams();
    if (filters?.dateRange) {
      params.append("startDate", filters.dateRange.start);
      params.append("endDate", filters.dateRange.end);
    }
    if (filters?.vehicleIds?.length)
      params.append("vehicleIds", filters.vehicleIds.join(","));
    if (filters?.page) params.append("page", filters.page.toString());
    if (filters?.limit) params.append("limit", filters.limit.toString());
    return apiClient.get(`${BASE_PATH}/predictions?${params.toString()}`);
  },

  async getPrediction(id: string): Promise<Prediction> {
    return apiClient.get(`${BASE_PATH}/predictions/${id}`);
  },

  async generatePrediction(
    targetId: string,
    targetType: "vehicle" | "shipment" | "driver" | "route",
    type: string,
  ): Promise<Prediction> {
    return apiClient.post(`${BASE_PATH}/predictions/generate`, {
      targetId,
      targetType,
      type,
    });
  },

  // ============================================
  // REAL-TIME SUBSCRIPTIONS (WebSocket)
  // ============================================

  // These would be implemented with WebSocket connections
  // subscribeToVehicleLocations(callback: (locations: VehicleLocation[]) => void): () => void
  // subscribeToAlerts(callback: (alert: Alert) => void): () => void
  // subscribeToExceptions(callback: (exception: ShipmentException) => void): () => void
  // subscribeToGeofenceEvents(callback: (event: GeofenceEvent) => void): () => void
};
