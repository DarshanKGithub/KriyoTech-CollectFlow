import { apiClient } from "@/lib/api/client";
import type { Vehicle, CreateVehicleData } from "../types";

export interface VehicleFiltersParams {
  status?: string;
  search?: string;
  page?: number;
  limit?: number;
}

export interface PaginatedResponse<T> {
  data: T[];
  total: number;
  page: number;
  limit: number;
  totalPages: number;
}

export const fleetService = {
  async getVehicles(
    filters?: VehicleFiltersParams,
  ): Promise<PaginatedResponse<Vehicle>> {
    const params = new URLSearchParams();
    if (filters?.status) params.append("status", filters.status);
    if (filters?.search) params.append("search", filters.search);
    if (filters?.page) params.append("page", filters.page.toString());
    if (filters?.limit) params.append("limit", filters.limit.toString());

    return apiClient.get(`/fleet/vehicles?${params.toString()}`);
  },

  async getVehicle(id: string): Promise<Vehicle> {
    return apiClient.get(`/fleet/vehicles/${id}`);
  },

  async createVehicle(data: CreateVehicleData): Promise<Vehicle> {
    return apiClient.post("/fleet/vehicles", data);
  },

  async updateVehicle(
    id: string,
    data: Partial<CreateVehicleData>,
  ): Promise<Vehicle> {
    return apiClient.patch(`/fleet/vehicles/${id}`, data);
  },

  async deleteVehicle(id: string): Promise<void> {
    return apiClient.delete(`/fleet/vehicles/${id}`);
  },

  async getVehicleLocation(
    id: string,
  ): Promise<{ latitude: number; longitude: number }> {
    return apiClient.get(`/fleet/vehicles/${id}/location`);
  },

  async getVehicleHistory(
    id: string,
    startDate: string,
    endDate: string,
  ): Promise<
    Array<{ timestamp: string; location: string; fuelLevel: number }>
  > {
    return apiClient.get(
      `/fleet/vehicles/${id}/history?start=${startDate}&end=${endDate}`,
    );
  },
};
