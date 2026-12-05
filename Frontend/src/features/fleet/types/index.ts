// Fleet Feature Types
export interface CreateVehicleData {
  registrationNumber: string;
  model: string;
  capacity: number;
  fuelType: string;
}

export interface Vehicle {
  id: string;
  registrationNumber: string;
  model: string;
  manufacturer: string;
  year: number;
  capacity: number; // in kg
  fuelType: "diesel" | "petrol" | "cng" | "electric";
  status: "active" | "inactive" | "maintenance" | "retired";
  currentLocation: {
    address: string;
    latitude: number;
    longitude: number;
  };
  fuelLevel: number; // percentage
  lastServiceDate: string;
  nextServiceDue: string;
  insuranceExpiry: string;
  fitnessCertificateExpiry: string;
  permitExpiry: string;
  driverId?: string;
  branchId: string;
  createdAt: string;
  updatedAt: string;
}

export interface Driver {
  id: string;
  name: string;
  phone: string;
  licenseNumber: string;
  licenseExpiry: string;
  status: "active" | "inactive" | "on-leave";
  assignedVehicleId?: string;
  branchId: string;
  createdAt: string;
  updatedAt: string;
}

export interface Trip {
  id: string;
  vehicleId: string;
  driverId: string;
  startLocation: {
    address: string;
    latitude: number;
    longitude: number;
  };
  endLocation: {
    address: string;
    latitude: number;
    longitude: number;
  };
  startTime: string;
  endTime?: string;
  status: "planned" | "in-progress" | "completed" | "cancelled";
  distance: number; // in km
  fuelConsumed: number; // in liters
  expenses: TripExpense[];
  createdAt: string;
  updatedAt: string;
}

export interface TripExpense {
  id: string;
  tripId: string;
  type: "fuel" | "toll" | "food" | "maintenance" | "other";
  amount: number;
  description: string;
  receiptUrl?: string;
  timestamp: string;
}

export interface MaintenanceRecord {
  id: string;
  vehicleId: string;
  type: "scheduled" | "unscheduled" | "emergency";
  description: string;
  cost: number;
  serviceDate: string;
  nextServiceDue: string;
  vendorId?: string;
  documents: string[];
  status: "pending" | "in-progress" | "completed";
  createdAt: string;
  updatedAt: string;
}

export interface FuelRecord {
  id: string;
  vehicleId: string;
  driverId: string;
  quantity: number; // in liters
  amount: number;
  pricePerLiter: number;
  fuelType: "diesel" | "petrol" | "cng" | "electric";
  location: string;
  odometerReading: number;
  timestamp: string;
  receiptUrl?: string;
}
