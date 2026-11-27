import { useSelector, useDispatch } from 'react-redux';
import { RootState, AppDispatch } from '../store';
import { useCallback } from 'react';
import { apiFetch } from '../services/api';
import {
  setVehicles,
  addVehicle,
  updateVehicle,
  removeVehicle,
  setLoading,
  setError,
  setFilters,
} from '../store/slices/vehiclesSlice';

export function useVehicles() {
  const dispatch = useDispatch<AppDispatch>();
  const { vehicles, isLoading, error, filters } = useSelector(
    (state: RootState) => state.vehicles
  );

  const loadVehicles = useCallback(async (params?: Record<string, string>) => {
    dispatch(setLoading(true));
    try {
      const query = new URLSearchParams(params).toString();
      const response = await apiFetch(`/fleet/vehicles?${query}`);
      if (response.ok) {
        const data = await response.json();
        dispatch(setVehicles(data.results || []));
      } else {
        dispatch(setError('Failed to load vehicles'));
      }
    } catch (err) {
      dispatch(setError('Network error'));
    } finally {
      dispatch(setLoading(false));
    }
  }, [dispatch]);

  const createVehicle = useCallback(async (vehicleData: any) => {
    try {
      const response = await apiFetch('/fleet/vehicles', {
        method: 'POST',
        body: JSON.stringify(vehicleData),
      });
      if (response.ok) {
        const vehicle = await response.json();
        dispatch(addVehicle(vehicle));
        return { success: true, vehicle };
      } else {
        const error = await response.json();
        return { success: false, error: error.detail };
      }
    } catch (err) {
      return { success: false, error: 'Network error' };
    }
  }, [dispatch]);

  const updateVehicleData = useCallback(async (vehicleId: string, data: any) => {
    try {
      const response = await apiFetch(`/fleet/vehicles/${vehicleId}`, {
        method: 'PATCH',
        body: JSON.stringify(data),
      });
      if (response.ok) {
        const vehicle = await response.json();
        dispatch(updateVehicle({ id: vehicleId, ...vehicle }));
        return { success: true };
      } else {
        return { success: false, error: 'Failed to update' };
      }
    } catch (err) {
      return { success: false, error: 'Network error' };
    }
  }, [dispatch]);

  const deleteVehicle = useCallback(async (vehicleId: string) => {
    try {
      const response = await apiFetch(`/fleet/vehicles/${vehicleId}`, {
        method: 'DELETE',
      });
      if (response.ok) {
        dispatch(removeVehicle(vehicleId));
        return { success: true };
      }
    } catch (err) {
      return { success: false, error: 'Failed to delete' };
    }
  }, [dispatch]);

  const setFiltersData = useCallback((filters: any) => {
    dispatch(setFilters(filters));
  }, [dispatch]);

  return {
    vehicles,
    isLoading,
    error,
    filters,
    loadVehicles,
    createVehicle,
    updateVehicle: updateVehicleData,
    deleteVehicle,
    setFilters: setFiltersData,
  };
}