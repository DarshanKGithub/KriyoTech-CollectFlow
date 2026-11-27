import { useSelector, useDispatch } from 'react-redux';
import { RootState, AppDispatch } from '../store';
import { useCallback } from 'react';
import { apiFetch } from '../services/api';
import {
  setTrips,
  addTrip,
  updateTrip,
  setActiveTrip,
  removeTrip,
  setLoading,
  setError,
  setFilters,
  addStop,
  updateStop,
  removeStop,
} from '../store/slices/tripsSlice';

export function useTrips() {
  const dispatch = useDispatch<AppDispatch>();
  const { trips, activeTrip, isLoading, error, filters } = useSelector(
    (state: RootState) => state.trips
  );

  const loadTrips = useCallback(async (params?: Record<string, string>) => {
    dispatch(setLoading(true));
    try {
      const query = new URLSearchParams(params).toString();
      const response = await apiFetch(`/fleet/trips?${query}`);
      if (response.ok) {
        const data = await response.json();
        dispatch(setTrips(data.results || []));
      } else {
        dispatch(setError('Failed to load trips'));
      }
    } catch (err) {
      dispatch(setError('Network error'));
    } finally {
      dispatch(setLoading(false));
    }
  }, [dispatch]);

  const createTrip = useCallback(async (tripData: any) => {
    try {
      const response = await apiFetch('/fleet/trips', {
        method: 'POST',
        body: JSON.stringify(tripData),
      });
      if (response.ok) {
        const trip = await response.json();
        dispatch(addTrip(trip));
        return { success: true, trip };
      } else {
        const error = await response.json();
        return { success: false, error: error.detail };
      }
    } catch (err) {
      return { success: false, error: 'Network error' };
    }
  }, [dispatch]);

  const updateTripData = useCallback(async (tripId: string, data: any) => {
    try {
      const response = await apiFetch(`/fleet/trips/${tripId}`, {
        method: 'PATCH',
        body: JSON.stringify(data),
      });
      if (response.ok) {
        const trip = await response.json();
        dispatch(updateTrip({ id: tripId, ...trip }));
        return { success: true };
      } else {
        return { success: false, error: 'Failed to update' };
      }
    } catch (err) {
      return { success: false, error: 'Network error' };
    }
  }, [dispatch]);

  const startTrip = useCallback(async (tripId: string, odometer?: number) => {
    return updateTripData(tripId, {
      status: 'IN_PROGRESS',
      startsAt: new Date().toISOString(),
      startOdometer: odometer,
    });
  }, [updateTripData]);

  const completeTrip = useCallback(async (tripId: string, odometer?: number, podMediaId?: string) => {
    return updateTripData(tripId, {
      status: 'COMPLETED',
      endsAt: new Date().toISOString(),
      endOdometer: odometer,
      podMediaId,
    });
  }, [updateTripData]);

  const cancelTrip = useCallback(async (tripId: string, reason: string) => {
    return updateTripData(tripId, {
      status: 'CANCELLED',
      cancellationReason: reason,
      cancelledAt: new Date().toISOString(),
    });
  }, [updateTripData]);

  const loadActiveTrip = useCallback(async (tripId: string) => {
    try {
      const response = await apiFetch(`/fleet/trips/${tripId}`);
      if (response.ok) {
        const trip = await response.json();
        dispatch(setActiveTrip(trip));
      }
    } catch (err) {
      console.error('Failed to load active trip:', err);
    }
  }, [dispatch]);

  const addTripStop = useCallback(async (tripId: string, stopData: any) => {
    try {
      const response = await apiFetch(`/fleet/trips/${tripId}/stops`, {
        method: 'POST',
        body: JSON.stringify(stopData),
      });
      if (response.ok) {
        const stop = await response.json();
        dispatch(addStop({ tripId, stop }));
        return { success: true, stop };
      }
    } catch (err) {
      return { success: false, error: 'Failed to add stop' };
    }
  }, [dispatch]);

  const updateTripStop = useCallback(async (tripId: string, stop: any) => {
    try {
      const response = await apiFetch(`/fleet/trips/${tripId}/stops/${stop.id}`, {
        method: 'PATCH',
        body: JSON.stringify(stop),
      });
      if (response.ok) {
        const updatedStop = await response.json();
        dispatch(updateStop({ tripId, stop: updatedStop }));
        return { success: true };
      }
    } catch (err) {
      return { success: false, error: 'Failed to update stop' };
    }
  }, [dispatch]);

  const completeStop = useCallback(async (tripId: string, stopId: string, podMediaId?: string) => {
    return updateStop({ tripId, stop: { id: stopId, status: 'COMPLETED', podReceived: true, podMediaId } });
  }, [updateStop]);

  const setFiltersData = useCallback((filters: any) => {
    dispatch(setFilters(filters));
  }, [dispatch]);

  return {
    trips,
    activeTrip,
    isLoading,
    error,
    filters,
    loadTrips,
    createTrip,
    updateTrip: updateTripData,
    startTrip,
    completeTrip,
    cancelTrip,
    loadActiveTrip,
    addTripStop,
    updateTripStop,
    completeStop,
    setFilters: setFiltersData,
  };
}