import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { controlTowerApi } from "../services";
import type {
  ControlTowerDashboardData,
  ControlTowerKPIs,
  VehicleLocation,
  Shipment,
  ShipmentException,
  Alert,
  ActionItem,
  Geofence,
  GeofenceEvent,
  DetentionEvent,
  RouteDeviation,
  Prediction,
  ControlTowerFilters,
  GPSLocation,
  PaginatedResponse,
} from "../types";

// ============================================
// QUERY KEYS
// ============================================

export const controlTowerKeys = {
  all: ["control-tower"] as const,
  dashboard: (filters?: ControlTowerFilters) =>
    [...controlTowerKeys.all, "dashboard", filters] as const,
  kpis: (filters?: ControlTowerFilters) =>
    [...controlTowerKeys.all, "kpis", filters] as const,
  vehicleLocations: (filters?: ControlTowerFilters) =>
    [...controlTowerKeys.all, "vehicle-locations", filters] as const,
  vehicleLocation: (vehicleId: string) =>
    [...controlTowerKeys.all, "vehicle-location", vehicleId] as const,
  vehicleLocationHistory: (
    vehicleId: string,
    startDate: string,
    endDate: string,
  ) =>
    [
      ...controlTowerKeys.all,
      "vehicle-location-history",
      vehicleId,
      startDate,
      endDate,
    ] as const,
  vehiclesNearby: (lat: number, lng: number, radius: number) =>
    [...controlTowerKeys.all, "vehicles-nearby", lat, lng, radius] as const,
  shipments: (
    filters?: ControlTowerFilters & { page?: number; limit?: number },
  ) => [...controlTowerKeys.all, "shipments", filters] as const,
  shipment: (id: string) => [...controlTowerKeys.all, "shipment", id] as const,
  shipmentTracking: (id: string) =>
    [...controlTowerKeys.all, "shipment-tracking", id] as const,
  exceptions: (
    filters?: ControlTowerFilters & { page?: number; limit?: number },
  ) => [...controlTowerKeys.all, "exceptions", filters] as const,
  exception: (id: string) =>
    [...controlTowerKeys.all, "exception", id] as const,
  alerts: (
    filters?: ControlTowerFilters & {
      page?: number;
      limit?: number;
      unreadOnly?: boolean;
    },
  ) => [...controlTowerKeys.all, "alerts", filters] as const,
  alert: (id: string) => [...controlTowerKeys.all, "alert", id] as const,
  actions: (
    filters?: ControlTowerFilters & {
      page?: number;
      limit?: number;
      status?: string[];
    },
  ) => [...controlTowerKeys.all, "actions", filters] as const,
  action: (id: string) => [...controlTowerKeys.all, "action", id] as const,
  geofences: () => [...controlTowerKeys.all, "geofences"] as const,
  geofence: (id: string) => [...controlTowerKeys.all, "geofence", id] as const,
  geofenceEvents: (
    filters?: ControlTowerFilters & { page?: number; limit?: number },
  ) => [...controlTowerKeys.all, "geofence-events", filters] as const,
  detentionEvents: (
    filters?: ControlTowerFilters & { page?: number; limit?: number },
  ) => [...controlTowerKeys.all, "detention-events", filters] as const,
  activeDetentionEvents: () =>
    [...controlTowerKeys.all, "detention-events", "active"] as const,
  routeDeviations: (
    filters?: ControlTowerFilters & { page?: number; limit?: number },
  ) => [...controlTowerKeys.all, "route-deviations", filters] as const,
  activeRouteDeviations: () =>
    [...controlTowerKeys.all, "route-deviations", "active"] as const,
  predictions: (
    filters?: ControlTowerFilters & { page?: number; limit?: number },
  ) => [...controlTowerKeys.all, "predictions", filters] as const,
  prediction: (id: string) =>
    [...controlTowerKeys.all, "prediction", id] as const,
};

// ============================================
// DASHBOARD & KPIs
// ============================================

export function useControlTowerDashboard(filters?: ControlTowerFilters) {
  return useQuery({
    queryKey: controlTowerKeys.dashboard(filters),
    queryFn: () => controlTowerApi.getDashboardData(filters),
    refetchInterval: 30000, // 30 seconds for real-time feel
    staleTime: 10000,
  });
}

export function useControlTowerKPIs(filters?: ControlTowerFilters) {
  return useQuery({
    queryKey: controlTowerKeys.kpis(filters),
    queryFn: () => controlTowerApi.getKPIs(filters),
    refetchInterval: 60000, // 1 minute
    staleTime: 30000,
  });
}

// ============================================
// LIVE FLEET TRACKING
// ============================================

export function useVehicleLocations(filters?: ControlTowerFilters) {
  return useQuery({
    queryKey: controlTowerKeys.vehicleLocations(filters),
    queryFn: () => controlTowerApi.getVehicleLocations(filters),
    refetchInterval: 15000, // 15 seconds for live tracking
    staleTime: 5000,
  });
}

export function useVehicleLocation(vehicleId: string) {
  return useQuery({
    queryKey: controlTowerKeys.vehicleLocation(vehicleId),
    queryFn: () => controlTowerApi.getVehicleLocation(vehicleId),
    enabled: !!vehicleId,
    refetchInterval: 10000,
    staleTime: 5000,
  });
}

export function useVehicleLocationHistory(
  vehicleId: string,
  startDate: string,
  endDate: string,
) {
  return useQuery({
    queryKey: controlTowerKeys.vehicleLocationHistory(
      vehicleId,
      startDate,
      endDate,
    ),
    queryFn: () =>
      controlTowerApi.getVehicleLocationHistory(vehicleId, startDate, endDate),
    enabled: !!vehicleId && !!startDate && !!endDate,
    staleTime: 60000,
  });
}

export function useVehiclesNearby(
  latitude: number,
  longitude: number,
  radiusKm: number = 10,
) {
  return useQuery({
    queryKey: controlTowerKeys.vehiclesNearby(latitude, longitude, radiusKm),
    queryFn: () =>
      controlTowerApi.getVehiclesNearLocation(latitude, longitude, radiusKm),
    enabled: !!latitude && !!longitude,
    staleTime: 30000,
  });
}

export function useUpdateVehicleLocation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      vehicleId,
      location,
    }: {
      vehicleId: string;
      location: GPSLocation;
    }) => controlTowerApi.updateVehicleLocation(vehicleId, location),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.vehicleLocation(variables.vehicleId),
      });
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.vehicleLocations(),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.dashboard() });
    },
  });
}

// ============================================
// SHIPMENT VISIBILITY
// ============================================

export function useShipments(
  filters?: ControlTowerFilters & { page?: number; limit?: number },
) {
  return useQuery({
    queryKey: controlTowerKeys.shipments(filters),
    queryFn: () => controlTowerApi.getShipments(filters),
    refetchInterval: 30000,
    staleTime: 10000,
  });
}

export function useShipment(id: string) {
  return useQuery({
    queryKey: controlTowerKeys.shipment(id),
    queryFn: () => controlTowerApi.getShipment(id),
    enabled: !!id,
    staleTime: 15000,
  });
}

export function useShipmentTracking(id: string) {
  return useQuery({
    queryKey: controlTowerKeys.shipmentTracking(id),
    queryFn: () => controlTowerApi.getShipmentTracking(id),
    enabled: !!id,
    refetchInterval: 20000,
    staleTime: 10000,
  });
}

export function useUpdateShipmentETA() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ shipmentId, eta }: { shipmentId: string; eta: string }) =>
      controlTowerApi.updateShipmentETA(shipmentId, eta),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.shipment(variables.shipmentId),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.shipments() });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.dashboard() });
    },
  });
}

// ============================================
// EXCEPTION MANAGEMENT
// ============================================

export function useExceptions(
  filters?: ControlTowerFilters & { page?: number; limit?: number },
) {
  return useQuery({
    queryKey: controlTowerKeys.exceptions(filters),
    queryFn: () => controlTowerApi.getExceptions(filters),
    select: (response) => response.data,
    refetchInterval: 20000,
    staleTime: 10000,
  });
}

export function useException(id: string) {
  return useQuery({
    queryKey: controlTowerKeys.exception(id),
    queryFn: () => controlTowerApi.getException(id),
    enabled: !!id,
    staleTime: 15000,
  });
}

export function useCreateException() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: controlTowerApi.createException,
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.exceptions(),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.dashboard() });
    },
  });
}

export function useUpdateException() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      id,
      updates,
    }: {
      id: string;
      updates: Partial<ShipmentException>;
    }) => controlTowerApi.updateException(id, updates),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.exception(variables.id),
      });
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.exceptions(),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.dashboard() });
    },
  });
}

export function useAcknowledgeException() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, userId }: { id: string; userId: string }) =>
      controlTowerApi.acknowledgeException(id, userId),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.exception(variables.id),
      });
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.exceptions(),
      });
    },
  });
}

export function useResolveException() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      id,
      resolution,
      userId,
    }: {
      id: string;
      resolution: string;
      userId: string;
    }) => controlTowerApi.resolveException(id, resolution, userId),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.exception(variables.id),
      });
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.exceptions(),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.dashboard() });
    },
  });
}

export function useEscalateException() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      id,
      escalatedTo,
      reason,
    }: {
      id: string;
      escalatedTo: string;
      reason: string;
    }) => controlTowerApi.escalateException(id, escalatedTo, reason),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.exception(variables.id),
      });
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.exceptions(),
      });
    },
  });
}

// ============================================
// ALERT MANAGEMENT
// ============================================

export function useAlerts(
  filters?: ControlTowerFilters & {
    page?: number;
    limit?: number;
    unreadOnly?: boolean;
  },
) {
  return useQuery({
    queryKey: controlTowerKeys.alerts(filters),
    queryFn: () => controlTowerApi.getAlerts(filters),
    select: (response) => response.data,
    refetchInterval: 15000,
    staleTime: 5000,
  });
}

export function useAlert(id: string) {
  return useQuery({
    queryKey: controlTowerKeys.alert(id),
    queryFn: () => controlTowerApi.getAlert(id),
    enabled: !!id,
    staleTime: 15000,
  });
}

export function useAcknowledgeAlert() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, userId }: { id: string; userId: string }) =>
      controlTowerApi.acknowledgeAlert(id, userId),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.alert(variables.id),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.alerts() });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.dashboard() });
    },
  });
}

export function useDismissAlert() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, userId }: { id: string; userId: string }) =>
      controlTowerApi.dismissAlert(id, userId),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.alert(variables.id),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.alerts() });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.dashboard() });
    },
  });
}

export function useMarkAlertAsRead() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => controlTowerApi.markAlertAsRead(id),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.alert(variables),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.alerts() });
    },
  });
}

export function useBulkAcknowledgeAlerts() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      alertIds,
      userId,
    }: {
      alertIds: string[];
      userId: string;
    }) => controlTowerApi.bulkAcknowledgeAlerts(alertIds, userId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.alerts() });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.dashboard() });
    },
  });
}

// ============================================
// ACTION MANAGEMENT
// ============================================

export function useActions(
  filters?: ControlTowerFilters & {
    page?: number;
    limit?: number;
    status?: string[];
  },
) {
  return useQuery({
    queryKey: controlTowerKeys.actions(filters),
    queryFn: () => controlTowerApi.getActions(filters),
    select: (response) => response.data,
    refetchInterval: 30000,
    staleTime: 10000,
  });
}

export function useAction(id: string) {
  return useQuery({
    queryKey: controlTowerKeys.action(id),
    queryFn: () => controlTowerApi.getAction(id),
    enabled: !!id,
    staleTime: 15000,
  });
}

export function useCreateAction() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: controlTowerApi.createAction,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.actions() });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.dashboard() });
    },
  });
}

export function useUpdateAction() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      id,
      updates,
    }: {
      id: string;
      updates: Partial<ActionItem>;
    }) => controlTowerApi.updateAction(id, updates),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.action(variables.id),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.actions() });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.dashboard() });
    },
  });
}

export function useStartAction() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, userId }: { id: string; userId: string }) =>
      controlTowerApi.startAction(id, userId),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.action(variables.id),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.actions() });
    },
  });
}

export function useCompleteAction() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      id,
      userId,
      result,
    }: {
      id: string;
      userId: string;
      result: string;
    }) => controlTowerApi.completeAction(id, userId, result),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.action(variables.id),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.actions() });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.dashboard() });
    },
  });
}

export function useCompleteActionStep() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      actionId,
      stepId,
      userId,
      result,
    }: {
      actionId: string;
      stepId: string;
      userId: string;
      result?: string;
    }) => controlTowerApi.completeActionStep(actionId, stepId, userId, result),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.action(variables.actionId),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.actions() });
    },
  });
}

export function useCancelAction() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      id,
      userId,
      reason,
    }: {
      id: string;
      userId: string;
      reason: string;
    }) => controlTowerApi.cancelAction(id, userId, reason),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.action(variables.id),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.actions() });
    },
  });
}

// ============================================
// GEOFENCING
// ============================================

export function useGeofences() {
  return useQuery({
    queryKey: controlTowerKeys.geofences(),
    queryFn: controlTowerApi.getGeofences,
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
}

export function useGeofence(id: string) {
  return useQuery({
    queryKey: controlTowerKeys.geofence(id),
    queryFn: () => controlTowerApi.getGeofence(id),
    enabled: !!id,
    staleTime: 5 * 60 * 1000,
  });
}

export function useCreateGeofence() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: controlTowerApi.createGeofence,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.geofences() });
    },
  });
}

export function useUpdateGeofence() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, updates }: { id: string; updates: Partial<Geofence> }) =>
      controlTowerApi.updateGeofence(id, updates),
    onSuccess: (data, variables) => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.geofence(variables.id),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.geofences() });
    },
  });
}

export function useDeleteGeofence() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => controlTowerApi.deleteGeofence(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.geofences() });
    },
  });
}

export function useGeofenceEvents(
  filters?: ControlTowerFilters & { page?: number; limit?: number },
) {
  return useQuery({
    queryKey: controlTowerKeys.geofenceEvents(filters),
    queryFn: () => controlTowerApi.getGeofenceEvents(filters),
    refetchInterval: 30000,
    staleTime: 10000,
  });
}

// ============================================
// DETENTION MONITORING
// ============================================

export function useDetentionEvents(
  filters?: ControlTowerFilters & { page?: number; limit?: number },
) {
  return useQuery({
    queryKey: controlTowerKeys.detentionEvents(filters),
    queryFn: () => controlTowerApi.getDetentionEvents(filters),
    refetchInterval: 60000,
    staleTime: 30000,
  });
}

export function useActiveDetentionEvents() {
  return useQuery({
    queryKey: controlTowerKeys.activeDetentionEvents(),
    queryFn: controlTowerApi.getActiveDetentionEvents,
    refetchInterval: 30000,
    staleTime: 10000,
  });
}

// ============================================
// ROUTE MONITORING
// ============================================

export function useRouteDeviations(
  filters?: ControlTowerFilters & { page?: number; limit?: number },
) {
  return useQuery({
    queryKey: controlTowerKeys.routeDeviations(filters),
    queryFn: () => controlTowerApi.getRouteDeviations(filters),
    refetchInterval: 30000,
    staleTime: 10000,
  });
}

export function useActiveRouteDeviations() {
  return useQuery({
    queryKey: controlTowerKeys.activeRouteDeviations(),
    queryFn: controlTowerApi.getActiveRouteDeviations,
    refetchInterval: 20000,
    staleTime: 10000,
  });
}

// ============================================
// PREDICTIVE ANALYTICS
// ============================================

export function usePredictions(
  filters?: ControlTowerFilters & { page?: number; limit?: number },
) {
  return useQuery({
    queryKey: controlTowerKeys.predictions(filters),
    queryFn: () => controlTowerApi.getPredictions(filters),
    select: (response) => response.data,
    refetchInterval: 5 * 60 * 1000, // 5 minutes
    staleTime: 2 * 60 * 1000,
  });
}

export function usePrediction(id: string) {
  return useQuery({
    queryKey: controlTowerKeys.prediction(id),
    queryFn: () => controlTowerApi.getPrediction(id),
    enabled: !!id,
    staleTime: 5 * 60 * 1000,
  });
}

export function useGeneratePrediction() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      targetId,
      targetType,
      type,
    }: {
      targetId: string;
      targetType: "vehicle" | "shipment" | "driver" | "route";
      type: string;
    }) => controlTowerApi.generatePrediction(targetId, targetType, type),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: controlTowerKeys.predictions(),
      });
      queryClient.invalidateQueries({ queryKey: controlTowerKeys.dashboard() });
    },
  });
}
