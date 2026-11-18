"use client";

import Breadcrumbs from "@mui/material/Breadcrumbs";
import Box from "@mui/material/Box";
import Link from "@mui/material/Link";
import Typography from "@mui/material/Typography";
import NextLink from "next/link";
import { usePathname } from "next/navigation";
import { ChevronRight } from "lucide-react";

const labels: Record<string, string> = { fleet: "Fleet & trips", "work-orders": "Work orders", "ready-to-bill": "Ready to Bill", "admin-console": "Administration", grns: "Goods receipts", "create-trip": "Create a trip", "driver-salaries": "Driver salaries", "customer-invoices": "Customer invoices", "trip-reports": "Trip reports", "email-intake": "Email intake", "ai-review": "Invoice review" };
export function ProductBreadcrumbs({ allowedPaths, compact = false }: { allowedPaths?: string[]; compact?: boolean }) {
  const pathname = usePathname();
  const parts = pathname.split("/").filter(Boolean);
  const admin = parts[0] === "admin-console";
  const root = admin ? "/admin-console" : "/";
  const rootLabel = admin ? "Admin home" : "Overview";
  const ancestors = [{ href: root, name: rootLabel }];
  const start = admin ? 1 : 0;
  parts.slice(start).forEach((part, index) => {
    const href = `/${parts.slice(0, start + index + 1).join("/")}`;
    const name = /^[0-9a-f]{8}-/i.test(part)
      ? "Record details"
      : labels[part] || part.replaceAll("-", " ").replace(/^./, char => char.toUpperCase());
    ancestors.push({ href, name });
  });
  const page = ancestors[ancestors.length - 1];
  const parentCrumbs = ancestors.slice(0, -1).map(({ href, name }) => {
    const allowed = !allowedPaths || allowedPaths.includes(href);
    if (!allowed) return <Box component="span" key={href} title={name} className="block truncate">{href === root ? "Workspace" : name}</Box>;
    return <Link component={NextLink} key={href} href={href} underline="hover" color="inherit" className="block truncate" title={name}>{name}</Link>;
  });

  if (compact) return <Box component="nav" aria-label="Page location" sx={{ minWidth: 0, flex: 1 }}>
    {parentCrumbs.length > 0 && <Breadcrumbs component="div" separator={<ChevronRight size={12} aria-hidden />} sx={{
      display: { xs: 'none', sm: 'block' },
      mb: .25, color: '#53685C', fontFamily: 'inherit', fontSize: '.75rem', fontWeight: 600,
      '& ol': { flexWrap: 'nowrap' },
      '& .MuiBreadcrumbs-li': { minWidth: 0 },
      '& .MuiBreadcrumbs-separator': { mx: .5 },
    }}>{parentCrumbs}</Breadcrumbs>}
    <Box aria-current="page" title={page.name} className="truncate" sx={{
      color: 'var(--brand-text)', fontSize: { xs: '1rem', sm: '1.25rem' },
      fontWeight: 700, letterSpacing: '-.025em', lineHeight: 1.25,
    }}>{page.name}</Box>
  </Box>;

  return <Breadcrumbs aria-label="Page location" sx={{ fontSize: 12, minWidth: 0 }}>
    {parentCrumbs}
    <Typography aria-current="page" color="text.primary" sx={{ fontSize: 12 }}>{page.name}</Typography>
  </Breadcrumbs>;
}
