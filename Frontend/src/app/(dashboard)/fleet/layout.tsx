import type { ReactNode } from "react";
import { FleetWorkspaceNav } from "@/components/fleet-workspace-nav";

export default function FleetLayout({ children }: { children: ReactNode }) {
  return (
    <div className="fleet-workspace">
      <FleetWorkspaceNav />
      {children}
    </div>
  );
}
