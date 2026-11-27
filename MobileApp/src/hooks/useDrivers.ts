import { useSelector, useDispatch } from 'react-redux';
import { RootState, AppDispatch } from '../store';
import { useCallback } from 'react';
import { apiFetch } from '../services/api';
import {
  setDrivers,
  addDriver,
  updateDriver,
  removeDriver,
  setScorecards,
  addScorecard,
  setLoading,
  setError,
} from '../store/slices/driversSlice';

export function useDrivers() {
  const dispatch = useDispatch<AppDispatch>();
  const { drivers, scorecards, isLoading, error } = useSelector(
    (state: RootState) => state.drivers
  );

  const loadDrivers = useCallback(async () => {
    dispatch(setLoading(true));
    try {
      const response = await apiFetch('/fleet/drivers');
      if (response.ok) {
        const data = await response.json();
        dispatch(setDrivers(data.results || []));
      } else {
        dispatch(setError('Failed to load drivers'));
      }
    } catch (err) {
      dispatch(setError('Network error'));
    } finally {
      dispatch(setLoading(false));
    }
  }, [dispatch]);

  const createDriver = useCallback(async (driverData: any) => {
    try {
      const response = await apiFetch('/fleet/drivers', {
        method: 'POST',
        body: JSON.stringify(driverData),
      });
      if (response.ok) {
        const driver = await response.json();
        dispatch(addDriver(driver));
        return { success: true, driver };
      } else {
        const error = await response.json();
        return { success: false, error: error.detail };
      }
    } catch (err) {
      return { success: false, error: 'Network error' };
    }
  }, [dispatch]);

  const updateDriverData = useCallback(async (driverId: string, data: any) => {
    try {
      const response = await apiFetch(`/fleet/drivers/${driverId}`, {
        method: 'PATCH',
        body: JSON.stringify(data),
      });
      if (response.ok) {
        const driver = await response.json();
        dispatch(updateDriver({ id: driverId, ...driver }));
        return { success: true };
      } else {
        return { success: false, error: 'Failed to update' };
      }
    } catch (err) {
      return { success: false, error: 'Network error' };
    }
  }, [dispatch]);

  const loadScorecards = useCallback(async (period: string = 'MONTHLY') => {
    try {
      const response = await apiFetch(`/fleet/driver/scorecards?period=${period}`);
      if (response.ok) {
        const data = await response.json();
        dispatch(setScorecards(data.results || []));
      }
    } catch (err) {
      console.error('Failed to load scorecards:', err);
    }
  }, [dispatch]);

  return {
    drivers,
    scorecards,
    isLoading,
    error,
    loadDrivers,
    createDriver,
    updateDriver: updateDriverData,
    loadScorecards,
  };
}