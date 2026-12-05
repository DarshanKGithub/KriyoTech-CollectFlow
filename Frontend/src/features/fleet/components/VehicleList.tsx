"use client";

import { useVehicles } from "@/features/fleet/hooks/useVehicles";
import { VehicleCard } from "@/features/fleet/components/VehicleCard";
import { Skeleton } from "@/components/ui/skeleton";
import type { Vehicle } from "@/features/fleet/types";

export function VehicleList() {
  const { data, isLoading, error } = useVehicles();

  if (isLoading) {
    return (
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {[...Array(8)].map((_, i) => (
          <Skeleton key={i} className="h-64" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-12">
        <p className="text-red-500">Failed to load vehicles</p>
      </div>
    );
  }

  if (!data?.data.length) {
    return (
      <div className="text-center py-12">
        <p className="text-muted-foreground">No vehicles found</p>
      </div>
    );
  }

  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {data.data.map((vehicle: Vehicle) => (
        <VehicleCard key={vehicle.id} vehicle={vehicle} />
      ))}
    </div>
  );
}
