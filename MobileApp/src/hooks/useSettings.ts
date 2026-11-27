import { useSelector, useDispatch } from 'react-redux';
import { RootState, AppDispatch } from '../store';
import { useCallback } from 'react';
import { setSettings, setSetting, resetSettings } from '../store/slices/settingsSlice';
import { MMKV } from 'react-native-mmkv';

const storage = new MMKV();

export function useSettings() {
  const dispatch = useDispatch<AppDispatch>();
  const settings = useSelector((state: RootState) => state.settings);

  const loadSettings = useCallback(async () => {
    // Load from MMKV
    const stored = storage.getString('app_settings');
    if (stored) {
      try {
        const parsed = JSON.parse(stored);
        dispatch(setSettings(parsed));
      } catch (err) {
        console.error('Failed to parse settings:', err);
      }
    }
  }, [dispatch]);

  const updateSetting = useCallback(
    <K extends keyof ReturnType<typeof useSelector>>(key: string, value: any) => {
      dispatch(setSetting({ key, value }));
      // Persist to MMKV
      const current = storage.getString('app_settings');
      let parsed = {};
      if (current) {
        try {
          parsed = JSON.parse(current);
        } catch (err) {
          parsed = {};
        }
      }
      parsed[key] = value;
      storage.set('app_settings', JSON.stringify(parsed));
    },
    [dispatch]
  );

  const updateMultipleSettings = useCallback(
    (newSettings: Record<string, any>) => {
      dispatch(setSettings(newSettings));
      // Persist to MMKV
      const current = storage.getString('app_settings');
      let parsed = {};
      if (current) {
        try {
          parsed = JSON.parse(current);
        } catch (err) {
          parsed = {};
        }
      }
      storage.set('app_settings', JSON.stringify({ ...parsed, ...newSettings }));
    },
    [dispatch]
  );

  const resetAllSettings = useCallback(() => {
    dispatch(resetSettings());
    storage.delete('app_settings');
  }, [dispatch]);

  return {
    ...useSelector((state: RootState) => state.settings),
    loadSettings,
    updateSetting,
    updateMultipleSettings,
    resetAllSettings,
  };
}