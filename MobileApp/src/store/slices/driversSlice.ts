import { createSlice, PayloadAction } from '@reduxjs/toolkit';

interface Driver {
  id: string;
  name: string;
  contactPhone: string;
  referenceCode?: string;
  userId?: string;
  status: string;
  notes: string;
  licenseNumber?: string;
  licenseExpiry?: string;
  badgeNumber?: string;
  badgeExpiry?: string;
  rating?: number;
  totalTrips: number;
  totalKm: number;
  createdAt: string;
  updatedAt: string;
}

interface DriverScoreCard {
  id: string;
  driverId: string;
  period: string;
  periodStart: string;
  periodEnd: string;
  overallScore: number;
  rating: string;
  safetyScore: number;
  fuelEfficiencyKmpl: number;
  onTimeDeliveryRate: number;
  bonusEligible: boolean;
  bonusAmount: number;
}

interface DriversState {
  drivers: Driver[];
  scorecards: DriverScoreCard[];
  isLoading: boolean;
  error: string | null;
  filters: {
    status?: string;
  };
}

const initialState: DriversState = {
  drivers: [],
  scorecards: [],
  isLoading: false,
  error: null,
  filters: {},
};

const driversSlice = createSlice({
  name: 'drivers',
  initialState,
  reducers: {
    setDrivers: (state, action: PayloadAction<Driver[]>) => {
      state.drivers = action.payload;
    },
    addDriver: (state, action: PayloadAction<Driver>) => {
      state.drivers.unshift(action.payload);
    },
    updateDriver: (state, action: PayloadAction<Partial<Driver> & { id: string }>) => {
      const index = state.drivers.findIndex(d => d.id === action.payload.id);
      if (index !== -1) {
        state.drivers[index] = { ...state.drivers[index], ...action.payload };
      }
    },
    removeDriver: (state, action: PayloadAction<string>) => {
      state.drivers = state.drivers.filter(d => d.id !== action.payload);
    },
    setScorecards: (state, action: PayloadAction<DriverScoreCard[]>) => {
      state.scorecards = action.payload;
    },
    addScorecard: (state, action: PayloadAction<DriverScoreCard>) => {
      state.scorecards.unshift(action.payload);
    },
    setLoading: (state, action: PayloadAction<boolean>) => {
      state.isLoading = action.payload;
    },
    setError: (state, action: PayloadAction<string | null>) => {
      state.error = action.payload;
    },
  },
});

export const {
  setDrivers,
  addDriver,
  updateDriver,
  removeDriver,
  setScorecards,
  addScorecard,
  setLoading,
  setError,
} = driversSlice.actions;

export default driversSlice.reducer;