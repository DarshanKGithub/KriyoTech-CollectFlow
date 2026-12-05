"use client";

import { useContext } from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  Bell,
  ChartNoAxesColumn,
  CircleAlert,
  ClipboardList,
  MapPin,
  Truck,
} from "lucide-react";
import { useLanguage } from "@/components/language-provider";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import { canShowNavigation } from "@/lib/navigation-access";

const destinations = [
  {
    href: "/control-tower/live-tracking",
    label: "Live Operations",
    description: "Track vehicles and in-progress trips.",
    icon: MapPin,
  },
  {
    href: "/control-tower/exceptions",
    label: "Exception Center",
    description: "Review transport incidents and exceptions.",
    icon: CircleAlert,
  },
  {
    href: "/control-tower/alerts",
    label: "Alert Center",
    description: "Review fleet alerts that need attention.",
    icon: Bell,
  },
  {
    href: "/control-tower/actions",
    label: "Action Center",
    description: "Track outstanding trip follow-ups.",
    icon: ClipboardList,
  },
  {
    href: "/control-tower/analytics",
    label: "Analytics",
    description: "Review operational fleet reports.",
    icon: ChartNoAxesColumn,
  },
  {
    href: "/fleet",
    label: "Fleet overview",
    description: "See your fleet and trip activity.",
    icon: Truck,
  },
];

export default function ControlTowerPage() {
  const { t } = useLanguage();
  const access = useContext(WorkspaceAccessContext);

  return (
    <main className="mx-auto w-full min-w-0 max-w-6xl px-4 py-6 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight text-foreground">
        {t("Control Tower")}
      </h1>
      <p className="mt-2 text-sm text-muted-foreground">
        {t(
          "Monitor fleet operations, resolve exceptions, and follow up on trips.",
        )}
      </p>
      <nav
        aria-label={t("Control Tower sections")}
        className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3"
      >
        {destinations
          .filter(({ href }) => canShowNavigation(href, access))
          .map(({ href, label, description, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              className="group flex min-w-0 items-start gap-3 rounded-xl border border-border bg-card p-4 text-card-foreground transition-colors hover:border-forest focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <Icon
                size={20}
                className="mt-0.5 shrink-0 text-forest"
                aria-hidden
              />
              <div className="min-w-0 flex-1">
                <h2 className="font-semibold">{t(label)}</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  {t(description)}
                </p>
              </div>
              <ArrowUpRight
                size={16}
                className="mt-0.5 shrink-0 text-muted-foreground group-hover:text-forest"
                aria-hidden
              />
            </Link>
          ))}
      </nav>
    </main>
  );
}
