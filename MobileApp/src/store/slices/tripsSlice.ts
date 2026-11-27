import { createSlice, PayloadAction } from '@reduxjs/toolkit';

interface TripStop {
  id: string;
  sequence: number;
  kind: string;
  address: string;
  latitude?: number;
  longitude?: number;
  status: string;
  plannedAt?: string;
  arrivedAt?: string;
  completedAt?: string;
  podReceived?: boolean;
  podMediaId?: string;
}

interface Trip {
  id: string;
  tripNumber: string;
  vehicleId?: string;
  vehicleReg?: string;
  driverId?: string;
  driverName?: string;
  origin: string;
  destination: string;
  originLat?: number;
  originLng?: number;
  destLat?: number;
  destLng?: number;
  pickupDueAt?: string;
  deliveryDueAt?: string;
  cargoDescription?: string;
  status: string;
  stops: TripStop[];
  startOdometer?: number;
  endOdometer?: number;
  startsAt?: string;
  endsAt?: string;
  distanceKm?: number;
  createdAt: string;
  updatedAt: string;
}

interface TripsState {
  trips: Trip[];
  activeTrip: Trip | null;
  isLoading: boolean;
  error: string | null;
  filters: {
    status?: string;
    vehicleId?: string;
    driverId?: string;
  };
}

const initialState: TripsState = {
  trips: [],
  activeTrip: null,
  isLoading: false,
  error: null,
  filters: {},
};

const tripsSlice = createSlice({
  name: 'trips',
  initialState,
  reducers: {
    setTrips: (state, action: PayloadAction<Trip[]>) => {
      state.trips = action.payload;
    },
    addTrip: (state, action: PayloadAction<Trip>) => {
      state.trips.unshift(action.payload);
    },
    updateTrip: (state, action: PayloadAction<Partial<Trip> & { id: string }>) => {
      const index = state.trips.findIndex(t => t.id === action.payload.id);
      if (index !== -1) {
        state.trips[index] = { ...state.trips[index], ...action.payload };
      }
      if (state.activeTrip?.id === action.payload.id) {
        state.activeTrip = { ...state.activeTrip, ...action.payload };
      }
    },
    setActiveTrip: (state, action: PayloadAction<Trip | null>) => {
      state.activeTrip = action.payload;
    },
    removeTrip: (state, action: PayloadAction<string>) => {
      state.trips = state.trips.filter(t => t.id !== action.payload);
      if (state.activeTrip?.id === action.payload) {
        state.activeTrip = null;
      }
    },
    setLoading: (state, action: PayloadAction<boolean>) => {
      state.isLoading = action.payload;
    },
    setError: (state, action: PayloadAction<string | null>) => {
      state.error = action.payload;
    },
    setFilters: (state, action: PayloadAction<Partial<TripsState['filters']>>) => {
      state.filters = { ...state.filters, ...action.payload };
    },
    addStop: (state, action: PayloadAction<{ tripId: string; stop: TripStop }>) => {
      const trip = state.trips.find(t => t.id === action.payload.tripId);
      if (trip) {
        trip.stops.push(action.payload.stop);
        trip.stops.sort((a, b) => a.sequence - b.sequence);
      }
    },
    updateStop: (state, action: PayloadAction<{ tripId: string; stop: TripStop }>) => {
      const trip = state.trips.find(t => t.id === action.payload.tripId);
      if (trip) {
        const stopIndex = trip.stops.findIndex(s => s.id === action.payload.stop.id);
        if (stopIndex !== -1) {
          trip.stops[stopIndex] = action.payload.stop;
        }
      }
    },
    removeStop: (state, action: PayloadAction<{ tripId: string; stopId: string }>) => {
      const trip = state.trips.find(t => t.id === action.payload.tripId);
      if (trip) {
        trip.stops = trip.stops.filter(s => s.id !== action.payload.stopId);
      }
    },
  },
});

export const {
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
} = tripsSlice.actions;

export default tripsSlice.reducer;