import { useSelector, useDispatch } from 'react-redux';
import { RootState, AppDispatch } from '../store';
import { useEffect, useRef } from 'react';
import * as Location from 'expo-location';
import { addPendingAction } from '../store/slices/syncSlice';
import { updateVehicle } from '../store/slices/vehiclesSlice';

interface LocationTrackingOptions {
  enableBackground?: boolean;
  accuracy?: Location.Accuracy;
  interval?: number; // milliseconds
  distanceFilter?: number; // meters
}

export function useLocationTracking(options: LocationTrackingOptions = {}) {
  const dispatch = useDispatch<AppDispatch>();
  const { user } = useSelector((state: RootState) => state.auth);
  const { locationTrackingEnabled, locationAccuracy, backgroundLocationUpdates } = useSelector(
    (state: RootState) => state.settings
  );

  const watchIdRef = useRef<Location.LocationSubscription | null>(null);
  const lastLocationRef = useRef<Location.LocationObjectCoords | null>(null);

  const startTracking = async () => {
    if (!locationTrackingEnabled || !user) return;

    // Request permissions
    const { status: foregroundStatus } = await Location.requestForegroundPermissionsAsync();
    if (foregroundStatus !== 'granted') {
      console.warn('Location permission not granted');
      return;
    }

    if (options.enableBackground) {
      const { status: backgroundStatus } = await Location.requestBackgroundPermissionsAsync();
      if (backgroundStatus !== 'granted') {
        console.warn('Background location permission not granted');
      }
    }

    // Start location updates
    watchIdRef.current = await Location.watchPositionAsync(
      {
        accuracy: options.accuracy || Location.Accuracy.High,
        timeInterval: options.interval || 30000, // 30 seconds
        distanceFilter: options.distanceFilter || 10, // 10 meters
        enablesBackgroundLocationUpdates: options.enableBackground ?? true,
        showsBackgroundLocationIndicator: true,
      },
      handleLocationUpdate
    );
  };

  const handleLocationUpdate = (location: Location.LocationObject) => {
    const coords = location.coords;
    const now = Date.now();

    // Throttle updates to avoid excessive API calls
    if (lastLocationRef.current) {
      const distance = calculateDistance(
        lastLocationRef.current.latitude,
        lastLocationRef.current.longitude,
        coords.latitude,
        coords.longitude
      );
      if (distance < 10) return; // Less than 10 meters, skip
    }

    lastLocationRef.current = coords;

    // Send location update to server
    sendLocationUpdate(coords);
  };

  const sendLocationUpdate = async (coords: Location.LocationObjectCoords) => {
    try {
      // Add to sync queue for offline support
      // In a real app, you'd send to API endpoint
      console.log('Location update:', {
        latitude: coords.latitude,
        longitude: coords.longitude,
        accuracy: coords.accuracy,
        speed: coords.speed,
        heading: coords.heading,
        timestamp: new Date().toISOString(),
      });
    } catch (err) {
      console.error('Failed to send location update:', err);
    }
  };

  const stopTracking = () => {
    if (watchIdRef.current) {
      watchIdRef.current.remove();
      watchIdRef.current = null;
    }
  };

  const calculateDistance = (
    lat1: number,
    lon1: number,
    lat2: number,
    lon2: number
  ): number => {
    const R = 6371e3; // Earth radius in meters
    const φ1 = (lat1 * Math.PI) / 180;
    const φ2 = (lat2 * Math.PI) / 180;
    const Δφ = ((lat2 - lat1) * Math.PI) / 180;
    const Δλ = ((lon2 - lon1) * Math.PI) / 180;

    const a =
      Math.sin(Δφ / 2) * Math.sin(Δφ / 2) +
      Math.cos((lat1 * Math.PI) / 180) *
        Math.cos((lat2 * Math.PI) / 180) *
        Math.sin(((lon2 - lon1) * Math.PI) / 180 / 2) *
        Math.sin(((lon2 - lon1) * Math.PI) / 180 / 2);
    const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));

    return R * c;
  };

  // Start/stop tracking based on settings
  useEffect(() => {
    if (locationTrackingEnabled) {
      startTracking();
    } else {
      // Stop tracking
    }

    return () => {
      // Cleanup on unmount
    };
  }, [locationTrackingEnabled]);

  return {
    startTracking,
    stopTracking: () => {}, // Placeholder
  };
}