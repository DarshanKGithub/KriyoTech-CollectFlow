import { createSlice, PayloadAction } from '@reduxjs/toolkit';

interface SyncState {
  pendingCount: number;
  lastSyncedAt: string | null;
  isSyncing: boolean;
  lastError: string | null;
  autoSyncEnabled: boolean;
  syncInterval: number; // minutes
}

interface PendingAction {
  id: string;
  type: string;
  payload: any;
  timestamp: string;
  retries: number;
}

interface SyncStateFull extends SyncState {
  pendingActions: PendingAction[];
}

const initialState: SyncStateFull = {
  pendingCount: 0,
  lastSyncedAt: null,
  isSyncing: false,
  lastError: null,
  autoSyncEnabled: true,
  syncInterval: 5, // minutes
  pendingActions: [],
};

const syncSlice = createSlice({
  name: 'sync',
  initialState,
  reducers: {
    addPendingAction: (state, action: PayloadAction<Omit<PendingAction, 'id' | 'timestamp' | 'retries'>>) => {
      const actionItem: PendingAction = {
        ...action.payload,
        id: Math.random().toString(36).substr(2, 9),
        timestamp: new Date().toISOString(),
        retries: 0,
      };
      state.pendingActions.push(actionItem);
      state.pendingCount = state.pendingActions.length;
    },
    removePendingAction: (state, action: PayloadAction<string>) => {
      state.pendingActions = state.pendingActions.filter(a => a.id !== action.payload);
      state.pendingCount = state.pendingActions.length;
    },
    incrementRetries: (state, action: PayloadAction<string>) => {
      const actionItem = state.pendingActions.find(a => a.id === action.payload);
      if (actionItem) {
        actionItem.retries += 1;
      }
    },
    setSyncing: (state, action: PayloadAction<boolean>) => {
      state.isSyncing = action.payload;
    },
    setLastSynced: (state, action: PayloadAction<string>) => {
      state.lastSyncedAt = action.payload;
      state.lastError = null;
    },
    setSyncError: (state, action: PayloadAction<string>) => {
      state.lastError = action.payload;
      state.isSyncing = false;
    },
    setAutoSyncEnabled: (state, action: PayloadAction<boolean>) => {
      state.autoSyncEnabled = action.payload;
    },
    setSyncInterval: (state, action: PayloadAction<number>) => {
      state.syncInterval = action.payload;
    },
    clearPendingActions: (state) => {
      state.pendingActions = [];
      state.pendingCount = 0;
    },
  },
});

export const {
  addPendingAction,
  removePendingAction,
  incrementRetries,
  setSyncing,
  setLastSynced,
  setSyncError,
  setAutoSyncEnabled,
  setSyncInterval,
  clearPendingActions,
} = syncSlice.actions;

export default syncSlice.reducer;