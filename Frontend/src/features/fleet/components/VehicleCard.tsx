"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Truck, MapPin, Fuel, Wrench } from "lucide-react";
import type { Vehicle } from "../types";

interface VehicleCardProps {
  vehicle: Vehicle;
  onClick?: () => void;
}

export function VehicleCard({ vehicle, onClick }: VehicleCardProps) {
  const statusColors: Record<Vehicle["status"], string> = {
    active: "bg-green-100 text-green-800",
    inactive: "bg-gray-100 text-gray-800",
    maintenance: "bg-yellow-100 text-yellow-800",
    retired: "bg-red-100 text-red-800",
  };

  const statusLabels: Record<Vehicle["status"], string> = {
    active: "Active",
    inactive: "Inactive",
    maintenance: "Maintenance",
    retired: "Retired",
  };

  return (
    <Card
      className="h-full transition-shadow hover:shadow-md"
      onClick={onClick}
    >
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <CardTitle className="text-lg">
            {vehicle.registrationNumber}
          </CardTitle>
          <Badge className={statusColors[vehicle.status]}>
            {statusLabels[vehicle.status]}
          </Badge>
        </div>
        <p className="text-sm text-muted-foreground">{vehicle.model}</p>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <MapPin className="h-4 w-4" />
          <span>{vehicle.currentLocation.address}</span>
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div className="flex items-center gap-2">
            <Fuel className="h-4 w-4 text-muted-foreground" />
            <div>
              <p className="text-xs text-muted-foreground">Fuel Level</p>
              <p className="font-medium">{vehicle.fuelLevel}%</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Wrench className="h-4 w-4 text-muted-foreground" />
            <div>
              <p className="text-xs text-muted-foreground">Last Service</p>
              <p className="font-medium text-sm">
                {new Date(vehicle.lastServiceDate).toLocaleDateString()}
              </p>
            </div>
          </div>
        </div>
        {vehicle.driverId && (
          <div className="flex items-center gap-2 text-sm">
            <Truck className="h-4 w-4 text-muted-foreground" />
            <span className="text-muted-foreground">
              Driver: {vehicle.driverId}
            </span>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
