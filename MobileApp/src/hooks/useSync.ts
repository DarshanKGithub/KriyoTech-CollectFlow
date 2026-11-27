import { useSelector, useDispatch } from 'react-redux';
import { RootState, AppDispatch } from '../store';
import {
  addPendingAction,
  removePendingAction,
  incrementRetries,
  setSyncing,
  setLastSynced,
  setSyncError,
  setAutoSyncEnabled,
  setSyncInterval,
  clearPendingActions,
} from '../store/slices/syncSlice';
import { apiFetch } from '../services/api';
import { useEffect, useRef } from 'react';

interface SyncOptions {
  onSuccess?: () => void;
  onError?: (error: string) => void;
}

export function useSync(options: SyncOptions = {}) {
  const dispatch = useDispatch<AppDispatch>();
  const { pendingCount, pendingActions, isSyncing, lastSyncedAt, autoSyncEnabled, syncInterval } = useSelector(
    (state: RootState) => state.sync
  );

  const intervalRef = useRef<NodeJS.Timeout | null>(null);

  const processPendingActions = async () => {
    if (pendingActions.length === 0) return;

    dispatch(setSyncing(true));

    for (const action of pendingActions) {
      try {
        const response = await apiFetch(action.type, {
          method: 'POST',
          body: JSON.stringify(action.payload),
        });

        if (response.ok) {
          dispatch(removePendingAction(action.id));
        } else {
          dispatch(incrementRetries(action.id));
          // Check if we should remove after max retries
          // We'll handle this in the next sync cycle
        }
      } catch (err) {
        console.error('Sync action failed:', err);
        dispatch(incrementRetries(action.id));
      }
    }

    dispatch(setSyncing(false));
    dispatch(setLastSynced(new Date().toISOString()));
    options.onSuccess?.();
  };

  // Process pending actions on mount and when they change
  useEffect(() => {
    if (pendingActions.length > 0 && !isSyncing) {
      processPendingActions();
    }
  }, [pendingActions.length, isSyncing]);

  // Auto-sync interval
  useEffect(() => {
    if (autoSyncEnabled && syncInterval > 0) {
      const interval = setInterval(() => {
        if (pendingCount > 0 && !isSyncing) {
          processPendingActions();
        }
      }, syncInterval * 60 * 1000);

      return () => clearInterval(interval);
    }
  }, [autoSyncEnabled, syncInterval, pendingCount, isSyncing]);

  const addAction = (type: string, payload: any) => {
    dispatch(addPendingAction({ type, payload }));
  };

  const removeAction = (id: string) => {
    dispatch(removePendingAction(id));
  };

  const syncNow = () => {
    processPendingActions();
  };

  const setAutoSync = (enabled: boolean) => {
    dispatch(setAutoSyncEnabled(enabled));
  };

  const setSyncInterval = (minutes: number) => {
    dispatch(setSyncInterval(minutes));
  };

  const clearPending = () => {
    dispatch(clearPendingActions());
  };

  return {
    pendingCount,
    pendingActions,
    isSyncing,
    lastSyncedAt: null, // Will be added to sync state
    autoSyncEnabled,
    syncInterval,
    addAction,
    removeAction,
    syncNow,
    setAutoSync,
    setSyncInterval,
    clearPending,
  };
}