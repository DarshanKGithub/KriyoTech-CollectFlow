import { configureStore } from '@reduxjs/toolkit';
import authSlice from './slices/authSlice';
import tripsSlice from './slices/tripsSlice';
import vehiclesSlice from './slices/vehiclesSlice';
import driversSlice from './slices/driversSlice';
import expensesSlice from './slices/expensesSlice';
import syncSlice from './slices/syncSlice';
import settingsSlice from './slices/settingsSlice';

export const store = configureStore({
  reducer: {
    auth: authSlice,
    trips: tripsSlice,
    vehicles: vehiclesSlice,
    drivers: driversSlice,
    expenses: expensesSlice,
    sync: syncSlice,
    settings: settingsSlice,
  },
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware({
      serializableCheck: {
        ignoredActions: ['persist/PERSIST', 'persist/REHYDRATE'],
      },
    }),
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;