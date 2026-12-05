"use client";

import Breadcrumbs from "@mui/material/Breadcrumbs";
import Box from "@mui/material/Box";
import Link from "@mui/material/Link";
import Typography from "@mui/material/Typography";
import NextLink from "next/link";
import { usePathname } from "next/navigation";
import { ChevronRight } from "lucide-react";
import { useLanguage } from "@/components/language-provider";
import { memo, useMemo } from "react";

const labels: Record<string, string> = {
  fleet: "Fleet & trips",
  "work-orders": "Work orders",
  "ready-to-bill": "Ready to Bill",
  "admin-console": "Administration",
  grns: "Goods receipts",
  "create-trip": "Create a trip",
  "driver-salaries": "Driver salaries",
  "customer-invoices": "Customer invoices",
  "trip-reports": "Trip reports",
  "email-intake": "Email intake",
  "ai-review": "Invoice review",
};

interface ProductBreadcrumbsProps {
  allowedPaths?: string[];
  compact?: boolean;
}

function ProductBreadcrumbsInner({
  allowedPaths,
  compact = false,
}: ProductBreadcrumbsProps) {
  const { t } = useLanguage();
  const pathname = usePathname();

  const ancestors = useMemo(() => {
    const parts = pathname.split("/").filter(Boolean);
    const admin = parts[0] === "admin-console";
    const root = admin ? "/admin-console" : "/";
    const rootLabel = t(admin ? "Admin home" : "Overview");
    const result = [{ href: root, name: rootLabel }];
    const start = admin ? 1 : 0;
    parts.slice(start).forEach((part, index) => {
      const href = `/${parts.slice(0, start + index + 1).join("/")}`;
      const name = /^[0-9a-f]{8}-/i.test(part)
        ? "Record details"
        : labels[part] ||
          part.replaceAll("-", " ").replace(/^./, (char) => char.toUpperCase());
      result.push({ href, name: t(name) });
    });
    return result;
  }, [pathname, t]);

  const page = ancestors[ancestors.length - 1];
  const parentCrumbs = useMemo(
    () =>
      ancestors.slice(0, -1).map(({ href, name }) => {
        const allowed = !allowedPaths || allowedPaths.includes(href);
        if (!allowed)
          return (
            <Box
              component="span"
              key={href}
              title={name}
              className="block truncate"
              sx={{ fontFamily: "var(--font-sans)" }}
            >
              {href ===
              (pathname.startsWith("/admin-console") ? "/admin-console" : "/")
                ? t("Workspace")
                : name}
            </Box>
          );
        return (
          <Link
            component={NextLink}
            key={href}
            href={href}
            underline="hover"
            color="inherit"
            className="block truncate"
            title={name}
            sx={{ fontFamily: "var(--font-sans)" }}
          >
            {name}
          </Link>
        );
      }),
    [ancestors, allowedPaths, pathname, t],
  );

  if (compact)
    return (
      <Box
        component="nav"
        aria-label={t("Page location")}
        sx={{ minWidth: 0, flex: 1 }}
      >
        {parentCrumbs.length > 0 && (
          <Breadcrumbs
            component="div"
            separator={<ChevronRight size={12} aria-hidden />}
            sx={{
              display: { xs: "none", sm: "block" },
              mb: 0.25,
              color: "#53685C",
              fontFamily: "var(--font-industrial)",
              fontSize: ".75rem",
              fontWeight: 600,
              "& ol": { flexWrap: "nowrap" },
              "& .MuiBreadcrumbs-li": { minWidth: 0 },
              "& .MuiBreadcrumbs-separator": { mx: 0.5 },
            }}
          >
            {parentCrumbs}
          </Breadcrumbs>
        )}
        <Box
          aria-current="page"
          title={page.name}
          className="truncate"
          sx={{
            color: "var(--brand-text)",
            fontSize: { xs: "1rem", sm: "1.25rem" },
            fontWeight: 700,
            letterSpacing: "-.025em",
            lineHeight: 1.25,
            fontFamily: "var(--font-display)",
          }}
        >
          {page.name}
        </Box>
      </Box>
    );

  return (
    <Breadcrumbs
      aria-label={t("Page location")}
      sx={{ fontSize: 12, minWidth: 0, fontFamily: "var(--font-sans)" }}
    >
      {parentCrumbs}
      <Typography
        aria-current="page"
        color="text.primary"
        sx={{ fontSize: 12, fontFamily: "var(--font-sans)" }}
      >
        {page.name}
      </Typography>
    </Breadcrumbs>
  );
}

const ProductBreadcrumbsMemo = memo(ProductBreadcrumbsInner);

export function ProductBreadcrumbs(props: ProductBreadcrumbsProps) {
  return <ProductBreadcrumbsMemo {...props} />;
}
