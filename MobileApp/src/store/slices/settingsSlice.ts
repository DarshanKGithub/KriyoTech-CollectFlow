import { createSlice, PayloadAction } from '@reduxjs/toolkit';

interface SettingsState {
  apiBaseUrl: string;
  autoSyncEnabled: boolean;
  syncInterval: number; // minutes
  locationTrackingEnabled: boolean;
  locationAccuracy: 'high' | 'balanced' | 'low';
  backgroundLocationUpdates: boolean;
  offlineModeEnabled: boolean;
  maxOfflineDays: number;
  bluetoothPrinterEnabled: boolean;
  printerMacAddress?: string;
  pushNotificationsEnabled: boolean;
  voiceCommandsEnabled: boolean;
  darkMode: boolean;
  language: string;
  units: 'metric' | 'imperial';
}

const initialState: SettingsState = {
  apiBaseUrl: 'http://127.0.0.1:8000/api/v1',
  autoSyncEnabled: true,
  syncInterval: 5,
  locationTrackingEnabled: true,
  locationAccuracy: 'high',
  backgroundLocationUpdates: true,
  offlineModeEnabled: true,
  maxOfflineDays: 7,
  bluetoothPrinterEnabled: false,
  pushNotificationsEnabled: true,
  voiceCommandsEnabled: true,
  darkMode: false,
  language: 'en',
  units: 'metric',
};

const settingsSlice = createSlice({
  name: 'settings',
  initialState,
  reducers: {
    setSettings: (state, action: PayloadAction<Partial<SettingsState>>) => {
      Object.assign(state, action.payload);
    },
    setSetting: <K extends keyof SettingsState>(state, action: PayloadAction<{ key: K; value: SettingsState[K] }>) => {
      state[action.payload.key] = action.payload.value;
    },
    resetSettings: (state) => {
      Object.assign(state, initialState);
    },
  },
});

export const { setSettings, setSetting, resetSettings } = settingsSlice.actions;

export default settingsSlice.reducer;