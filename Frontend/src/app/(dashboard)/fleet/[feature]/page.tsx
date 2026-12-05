"use client";
import { useLanguage } from "@/components/language-provider";
import { UiH1, UiMain } from "@/components/product-ui";
import { AppLink as Link } from "@/components/product-ui";
import { useParams } from "next/navigation";
import FleetPage from "../page";
const fleetFeatures: Record<
  string,
  {
    title: string;
  }
> = {
  trucks: { title: "Trucks & drivers" },
  drivers: { title: "Drivers" },
  "create-trip": { title: "Create a trip" },
  "trip-reports": { title: "Trip reports" },
  "driver-salaries": { title: "Driver salary" },
  trips: { title: "Trip list" },
};
export default function FleetFeatureRoute() {
  const { t } = useLanguage();
  const { feature } = useParams<{
    feature: string;
  }>();
  const selected = fleetFeatures[feature];
  if (!selected)
    return (
      <UiMain className="w-full min-w-0 px-4 py-10 sm:px-6 lg:px-8">
        <UiH1 className="text-xl font-bold">
          {t("Fleet feature not found")}
        </UiH1>
        <Link
          href="/fleet"
          className="mt-3 inline-block text-sm font-semibold text-forest"
        >
          {t("Return to Fleet & trips")}
        </Link>
      </UiMain>
    );
  return <FleetPage />;
}
