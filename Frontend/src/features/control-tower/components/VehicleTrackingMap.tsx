"use client";

import { useEffect, useRef, useState } from "react";
import type { VehicleLocation, GPSLocation } from "../types";
import {
  Truck,
  MapPin,
  AlertTriangle,
  CheckCircle,
  Loader2,
} from "lucide-react";

interface VehicleTrackingMapProps {
  vehicles: VehicleLocation[];
  selectedVehicleId?: string;
  onVehicleClick?: (vehicle: VehicleLocation) => void;
  onVehicleSelect?: (vehicleId: string) => void;
  className?: string;
  height?: number;
  showTrails?: boolean;
  trails?: Record<string, GPSLocation[]>;
}

export function VehicleTrackingMap({
  vehicles,
  selectedVehicleId,
  onVehicleClick,
  onVehicleSelect,
  className = "",
  height = 500,
  showTrails = false,
  trails = {},
}: VehicleTrackingMapProps) {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const [mapLoaded, setMapLoaded] = useState(false);
  const [mapError, setMapError] = useState<string | null>(null);

  useEffect(() => {
    if (mapLoaded) return;
    const timer = setTimeout(() => setMapLoaded(true), 500);
    return () => clearTimeout(timer);
  }, [mapLoaded]);

  // In a real implementation, this would use Mapbox GL JS, Leaflet, or Google Maps
  // For now, we'll render a placeholder with vehicle list

  const getVehicleIcon = (vehicle: VehicleLocation) => {
    switch (vehicle.status) {
      case "breakdown":
        return <AlertTriangle className="w-5 h-5 text-red-500" />;
      case "maintenance":
        return <Loader2 className="w-5 h-5 text-purple-500 animate-spin" />;
      case "in_transit":
        return <Truck className="w-5 h-5 text-blue-500" />;
      case "available":
        return <CheckCircle className="w-5 h-5 text-green-500" />;
      case "loading":
      case "unloading":
        return <Truck className="w-5 h-5 text-yellow-500" />;
      default:
        return <Truck className="w-5 h-5 text-gray-500" />;
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case "in_transit":
        return "text-blue-600 bg-blue-100";
      case "available":
        return "text-green-600 bg-green-100";
      case "loading":
      case "unloading":
        return "text-yellow-600 bg-yellow-100";
      case "breakdown":
        return "text-red-600 bg-red-100";
      case "maintenance":
        return "text-purple-600 bg-purple-100";
      case "idle":
        return "text-gray-600 bg-gray-100";
      case "offline":
        return "text-gray-400 bg-gray-100";
      default:
        return "text-gray-600 bg-gray-100";
    }
  };

  return (
    <div className={`relative ${className}`} style={{ height }}>
      {/* Map Placeholder */}
      <div
        ref={mapContainerRef}
        className="absolute inset-0 bg-gray-100 rounded-lg border flex items-center justify-center"
        role="application"
        aria-label="Fleet tracking map"
      >
        {!mapLoaded && (
          <div className="text-center text-gray-500">
            <Loader2 className="w-8 h-8 animate-spin mx-auto mb-2" />
            <p>Loading map...</p>
          </div>
        )}

        {mapLoaded && mapError && (
          <div className="text-center text-red-500 p-4">
            <AlertTriangle className="w-8 h-8 mx-auto mb-2" />
            <p>Failed to load map: {mapError}</p>
            <button
              className="mt-2 text-sm underline"
              onClick={() => setMapLoaded(false)}
            >
              Retry
            </button>
          </div>
        )}

        {mapLoaded && !mapError && (
          <div className="absolute inset-0 bg-gradient-to-br from-blue-50 to-indigo-100 rounded-lg flex items-center justify-center">
            <div className="text-center p-8">
              <MapPin className="w-16 h-16 text-blue-300 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-700">
                Map Integration Placeholder
              </h3>
              <p className="text-gray-500 mt-2">
                Integrate with Mapbox GL JS, Leaflet, or Google Maps
              </p>
              <div className="mt-4 p-4 bg-white/50 rounded-lg text-left max-w-md mx-auto text-sm">
                <p className="font-medium mb-2">To implement real map:</p>
                <ul className="space-y-1 text-gray-600">
                  <li>• Install mapbox-gl or leaflet</li>
                  <li>• Add map token to environment</li>
                  <li>• Implement vehicle markers with real-time updates</li>
                  <li>• Add route lines, geofences, traffic layers</li>
                  <li>• Implement clustering for dense areas</li>
                </ul>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Vehicle List Overlay */}
      <div className="absolute top-4 right-4 w-72 max-h-[calc(100%-1rem)] bg-white rounded-lg shadow-lg border overflow-hidden">
        <div className="p-3 border-b flex items-center justify-between bg-gray-50">
          <h4 className="font-medium text-gray-900">
            Vehicles ({vehicles.length})
          </h4>
          <span className="text-xs text-gray-500">Live</span>
        </div>
        <div className="max-h-[calc(100%-2.5rem)] overflow-y-auto p-2">
          {vehicles.length === 0 ? (
            <p className="text-gray-500 text-center py-4 text-sm">
              No vehicles to display
            </p>
          ) : (
            <div className="space-y-1">
              {vehicles.map((vehicle) => (
                <button
                  key={vehicle.vehicleId}
                  onClick={() => {
                    onVehicleClick?.(vehicle);
                    onVehicleSelect?.(vehicle.vehicleId);
                  }}
                  className={`w-full text-left p-2 rounded-lg transition-colors ${
                    selectedVehicleId === vehicle.vehicleId
                      ? "bg-blue-50 border border-blue-200"
                      : "hover:bg-gray-50"
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <div
                      className={`p-1.5 rounded ${getStatusColor(vehicle.status)}`}
                    >
                      {getVehicleIcon(vehicle)}
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium truncate">
                        {vehicle.registrationNumber}
                      </p>
                      <p className="text-xs text-gray-500 truncate">
                        {vehicle.vehicleType}
                      </p>
                    </div>
                    {vehicle.isMoving && (
                      <span className="text-xs text-green-600 flex items-center gap-1">
                        <span className="w-1.5 h-1.5 bg-green-500 rounded-full animate-pulse"></span>
                        Moving
                      </span>
                    )}
                  </div>
                  {vehicle.driverName && (
                    <p className="text-xs text-gray-500 mt-1 ml-9">
                      {vehicle.driverName}
                    </p>
                  )}
                  <div className="flex items-center gap-2 mt-1 ml-9">
                    <span
                      className={`text-xs px-1.5 py-0.5 rounded ${getStatusColor(vehicle.status)}`}
                    >
                      {vehicle.status.replace(/_/g, " ")}
                    </span>
                    {vehicle.currentTripId && (
                      <span className="text-xs text-blue-600">
                        Trip: {vehicle.currentTripId.slice(0, 8)}
                      </span>
                    )}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Selected Vehicle Details */}
      {selectedVehicleId && (
        <div className="absolute bottom-4 left-4 w-80 bg-white rounded-lg shadow-lg border p-4">
          <div className="flex items-center justify-between mb-3">
            <h4 className="font-medium text-gray-900">Vehicle Details</h4>
            <button
              onClick={() => onVehicleSelect?.("")}
              className="text-gray-400 hover:text-gray-600"
            >
              ✕
            </button>
          </div>
          {vehicles.find((v) => v.vehicleId === selectedVehicleId) && (
            <div>
              <p>
                <strong>Status:</strong>{" "}
                {
                  vehicles.find((v) => v.vehicleId === selectedVehicleId)!
                    .status
                }
              </p>
              <p>
                <strong>Last Update:</strong>{" "}
                {new Date(
                  vehicles.find((v) => v.vehicleId === selectedVehicleId)!
                    .lastUpdate,
                ).toLocaleTimeString()}
              </p>
              <p>
                <strong>Location:</strong>{" "}
                {vehicles
                  .find((v) => v.vehicleId === selectedVehicleId)!
                  .latitude.toFixed(4)}
                ,{" "}
                {vehicles
                  .find((v) => v.vehicleId === selectedVehicleId)!
                  .longitude.toFixed(4)}
              </p>
              {vehicles.find((v) => v.vehicleId === selectedVehicleId)!
                .speed && (
                <p>
                  <strong>Speed:</strong>{" "}
                  {
                    vehicles.find((v) => v.vehicleId === selectedVehicleId)!
                      .speed
                  }{" "}
                  km/h
                </p>
              )}
              {vehicles.find((v) => v.vehicleId === selectedVehicleId)!
                .fuelLevel !== undefined && (
                <p>
                  <strong>Fuel:</strong>{" "}
                  {
                    vehicles.find((v) => v.vehicleId === selectedVehicleId)!
                      .fuelLevel
                  }
                  %
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ============================================
// Simple Map Component for Dashboard Embedding
// ============================================

interface SimpleMapProps {
  vehicles: VehicleLocation[];
  center?: { lat: number; lng: number };
  zoom?: number;
  className?: string;
  height?: number;
}

export function SimpleFleetMap({
  vehicles,
  center,
  zoom = 6,
  className = "",
  height = 300,
}: SimpleMapProps) {
  // Calculate bounds from vehicles if no center provided
  const calculatedCenter =
    center ||
    (vehicles.length > 0
      ? {
          lat:
            vehicles.reduce((sum, v) => sum + v.latitude, 0) / vehicles.length,
          lng:
            vehicles.reduce((sum, v) => sum + v.longitude, 0) / vehicles.length,
        }
      : { lat: 20.5937, lng: 78.9629 }); // Default to India center

  return (
    <div
      className={`relative bg-gray-100 rounded-lg border overflow-hidden ${className}`}
      style={{ height }}
    >
      <div className="absolute inset-0 flex items-center justify-center bg-gradient-to-br from-blue-50 to-indigo-50">
        <div className="text-center p-8">
          <MapPin className="w-12 h-12 text-blue-300 mx-auto mb-3" />
          <h4 className="font-medium text-gray-700">Fleet Map View</h4>
          <p className="text-sm text-gray-500 mt-1">
            {vehicles.length} vehicles tracked
          </p>
          <p className="text-xs text-gray-400 mt-2">
            Center: {calculatedCenter.lat.toFixed(2)},{" "}
            {calculatedCenter.lng.toFixed(2)}
          </p>
        </div>
      </div>

      {/* Vehicle count badges at corners */}
      <div className="absolute top-2 left-2 flex gap-1">
        {["in_transit", "available", "breakdown", "maintenance"].map(
          (status) => {
            const count = vehicles.filter((v) => v.status === status).length;
            if (count === 0) return null;
            const colors = {
              in_transit: "bg-blue-500",
              available: "bg-green-500",
              breakdown: "bg-red-500",
              maintenance: "bg-purple-500",
            };
            return (
              <span
                key={status}
                className={`px-2 py-1 text-xs font-medium text-white rounded ${colors[status as keyof typeof colors]}`}
              >
                {status === "in_transit"
                  ? "In Transit"
                  : status === "available"
                    ? "Available"
                    : status === "breakdown"
                      ? "Breakdown"
                      : "Maintenance"}
                : {count}
              </span>
            );
          },
        )}
      </div>
    </div>
  );
}
