import { createSlice, PayloadAction } from '@reduxjs/toolkit';

interface Vehicle {
  id: string;
  registrationNumber: string;
  makeModel: string;
  vehicleType: string;
  capacity: number;
  capacityUnit: string;
  expectedKmPerLitre: number;
  ownershipType: string;
  status: string;
  notes: string;
  currentOdometerKm?: number;
  lastServiceAt?: string;
  nextServiceDueKm?: number;
  isActive: boolean;
  createdAt: string;
  updatedAt: string;
}

interface VehiclesState {
  vehicles: Vehicle[];
  isLoading: boolean;
  error: string | null;
  filters: {
    status?: string;
    type?: string;
  };
}

const initialState: VehiclesState = {
  vehicles: [],
  isLoading: false,
  error: null,
  filters: {},
};

const vehiclesSlice = createSlice({
  name: 'vehicles',
  initialState,
  reducers: {
    setVehicles: (state, action: PayloadAction<Vehicle[]>) => {
      state.vehicles = action.payload;
    },
    addVehicle: (state, action: PayloadAction<Vehicle>) => {
      state.vehicles.unshift(action.payload);
    },
    updateVehicle: (state, action: PayloadAction<Partial<Vehicle> & { id: string }>) => {
      const index = state.vehicles.findIndex(v => v.id === action.payload.id);
      if (index !== -1) {
        state.vehicles[index] = { ...state.vehicles[index], ...action.payload };
      }
    },
    removeVehicle: (state, action: PayloadAction<string>) => {
      state.vehicles = state.vehicles.filter(v => v.id !== action.payload);
    },
    setLoading: (state, action: PayloadAction<boolean>) => {
      state.isLoading = action.payload;
    },
    setError: (state, action: PayloadAction<string | null>) => {
      state.error = action.payload;
    },
    setFilters: (state, action: PayloadAction<Partial<{ status?: string; type?: string }>>) => {
      state.filters = { ...state.filters, ...action.payload };
    },
  },
});

export const {
  setVehicles,
  addVehicle,
  updateVehicle,
  removeVehicle,
  setLoading,
  setError,
  setFilters,
} = vehiclesSlice.actions;

export default vehiclesSlice.reducer;