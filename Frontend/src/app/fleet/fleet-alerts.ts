export type FleetAlert = {
    id: string;
    kind: string;
    trip_id?: string;
    trip_number?: string;
    vehicle_id?: string;
    truck?: string;
    message: string;
    amount: string;
};

export const alertTypeLabel: Record<string, string> = {
    BUDGET_OVERRUN: "Over budget", DELIVERY_DELAY: "Delivery was late", DUPLICATE_RECEIPT: "Receipt used more than once",
    FUEL_COST_PER_KM_ANOMALY: "High fuel cost for distance", FUEL_PRICE_ANOMALY: "Fuel price looks high",
    LOW_FUEL_EFFICIENCY: "Low fuel efficiency", LOW_MARGIN: "Low trip earnings", MISSING_DELIVERY_PROOF: "Delivery proof missing",
    MISSING_FUEL_QUANTITY: "Fuel litres missing", MISSING_FUEL_RECORD: "Fuel cost missing", PREDICTED_DELIVERY_DELAY: "Delivery may be late",
    ROUTE_DISTANCE_ANOMALY: "Route distance looks unusual", TRUCK_DOCUMENT_EXPIRY: "Truck document due", TRUCK_MAINTENANCE_DUE: "Truck service due",
};
