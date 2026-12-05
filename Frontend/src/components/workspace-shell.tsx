"use client";
import { useLanguage, translateLabel } from "@/components/language-provider";
import { authStorage } from "@/lib/partner";
import Image from "next/image";

import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import { ChatbotLauncher } from "@/components/chatbot-launcher";
import { ProductBreadcrumbs } from "@/components/product-breadcrumbs";
import { NotificationBell } from "@/components/notification-bell";
import { BranchSwitcher } from "@/components/branch-switcher";
import { LanguagePicker } from "@/components/language-picker";
import { UiBox, UiSection } from "@/components/product-ui";
import { AppLink as Link } from "@/components/product-ui";
import Drawer from "@mui/material/Drawer";
import AppBar from "@mui/material/AppBar";
import Toolbar from "@mui/material/Toolbar";
import Avatar from "@mui/material/Avatar";
import ButtonBase from "@mui/material/ButtonBase";
import Divider from "@mui/material/Divider";
import ListItemText from "@mui/material/ListItemText";
import MenuListPopover from "@mui/material/Menu";
import MenuItem from "@mui/material/MenuItem";
import List from "@mui/material/List";
import ListItemButton from "@mui/material/ListItemButton";
import ListItemIcon from "@mui/material/ListItemIcon";
import ListSubheader from "@mui/material/ListSubheader";
import Collapse from "@mui/material/Collapse";
import Tooltip from "@mui/material/Tooltip";
import Chip from "@mui/material/Chip";
import IconButton from "@mui/material/IconButton";
import InputAdornment from "@mui/material/InputAdornment";
import TextField from "@mui/material/TextField";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState, useId, useMemo, memo } from "react";
import {
  Activity,
  Bell,
  BriefcaseBusiness,
  ChartNoAxesColumn,
  Check,
  ChevronDown,
  CircleAlert,
  CreditCard,
  Clock3,
  FileCheck2,
  FilePlus2,
  Files,
  FolderOpen,
  Fuel,
  LayoutDashboard,
  LogOut,
  Mail,
  MapPin,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Plug,
  ReceiptIndianRupee,
  MessageCircle,
  ScrollText,
  Search,
  Send,
  Settings2,
  ShieldCheck,
  Sparkles,
  Tags,
  Truck,
  UsersRound,
  Workflow,
  Wrench,
  X,
} from "lucide-react";
import { accessToken, apiFetch, workspaceKey } from "@/lib/api";
import {
  canShowNavigation,
  canUseChatbot,
  chatbotPath,
  filterNavigation,
  type NavigationAccess,
} from "@/lib/navigation-access";

type Profile = NavigationAccess & {
  email: string;
  name: string;
  tenant: string;
  workspace_key: string;
  role: string;
};
type WorkspaceChoice = {
  tenant: string;
  workspace_key: string;
  role: string;
};
type Summary = {
  total_invoices: number;
  exceptions: number;
  pending_approvals: number;
};
type NavItem = {
  label: string;
  href: string;
  icon: typeof LayoutDashboard;
  count?: keyof Summary;
  alert?: boolean;
  children?: NavItem[];
};

const NAV_GROUPS: { title: string; items: NavItem[] }[] = [
  {
    title: "Workspace",
    items: [
      { label: "Dashboard", href: "/", icon: LayoutDashboard },
      {
        label: "Control Tower",
        href: "/control-tower",
        icon: LayoutDashboard,
        children: [
          {
            label: "Live Operations",
            href: "/control-tower/live-tracking",
            icon: MapPin,
          },
          {
            label: "Exception Center",
            href: "/control-tower/exceptions",
            icon: CircleAlert,
          },
          { label: "Alert Center", href: "/control-tower/alerts", icon: Bell },
          {
            label: "Action Center",
            href: "/control-tower/actions",
            icon: Check,
          },
          {
            label: "Analytics",
            href: "/control-tower/analytics",
            icon: ChartNoAxesColumn,
          },
        ],
      },
      {
        label: "Needs attention",
        href: "/attention",
        icon: CircleAlert,
        alert: true,
      },
    ],
  },
  {
    title: "Commercial",
    items: [
      {
        label: "CRM & Sales",
        href: "/crm",
        icon: UsersRound,
        children: [
          {
            label: "Customer accounts",
            href: "/fleet/customers",
            icon: UsersRound,
          },
          {
            label: "Customer shipment portal",
            href: "/fleet/customer-portal",
            icon: Files,
          },
          {
            label: "Customer notifications",
            href: "/fleet/customer-notifications",
            icon: Bell,
          },
        ],
      },
      {
        label: "Quotations & Contracts",
        href: "/quotations",
        icon: ScrollText,
        children: [
          {
            label: "Contracts & rates",
            href: "/fleet/contracts",
            icon: FileCheck2,
          },
        ],
      },
      {
        label: "Transport Orders",
        href: "/fleet/orders",
        icon: FilePlus2,
        children: [
          { label: "LR management", href: "/fleet/lrs", icon: ScrollText },
          {
            label: "Booking history",
            href: "/fleet/booking-history",
            icon: Truck,
          },
        ],
      },
    ],
  },
  {
    title: "Operations",
    items: [
      {
        label: "Transportation",
        href: "/fleet",
        icon: Truck,
        children: [
          { label: "Return loads", href: "/fleet/return-loads", icon: Truck },
          {
            label: "Dock schedule",
            href: "/fleet/dock-schedule",
            icon: Clock3,
          },
          {
            label: "Fleet exception center",
            href: "/fleet/exception-center",
            icon: CircleAlert,
          },
        ],
      },
      {
        label: "Trips & Dispatch",
        href: "/fleet/dispatch",
        icon: Workflow,
        children: [
          {
            label: "Dispatch planner",
            href: "/fleet/dispatch-planner",
            icon: Workflow,
          },
          {
            label: "Create a trip",
            href: "/fleet/create-trip",
            icon: FilePlus2,
          },
          { label: "Trip register", href: "/fleet/trips", icon: Files },
          { label: "Trip follow-ups", href: "/fleet/follow-ups", icon: Bell },
        ],
      },
      {
        label: "Live Tracking",
        href: "/fleet/live-tracking",
        icon: MapPin,
        children: [
          {
            label: "Sites & geofences",
            href: "/fleet/geofences",
            icon: MapPin,
          },
          { label: "Trip alerts", href: "/fleet/alerts", icon: Bell },
        ],
      },
      {
        label: "Fleet Management",
        href: "/fleet/trucks",
        icon: Truck,
        children: [
          { label: "Maintenance", href: "/fleet/maintenance", icon: Wrench },
          {
            label: "Work orders",
            href: "/fleet/maintenance/work-orders",
            icon: FileCheck2,
          },
          {
            label: "Reliability",
            href: "/fleet/reliability",
            icon: ChartNoAxesColumn,
          },
          { label: "Fuel management", href: "/fleet/fuel", icon: Fuel },
          { label: "Tyres", href: "/fleet/tyres", icon: Wrench },
          { label: "Workshop", href: "/fleet/workshop", icon: Wrench },
          { label: "Incidents", href: "/fleet/incidents", icon: CircleAlert },
        ],
      },
      {
        label: "Driver Management",
        href: "/fleet/drivers",
        icon: UsersRound,
        children: [
          {
            label: "Driver scorecard",
            href: "/fleet/driver-scorecard",
            icon: ChartNoAxesColumn,
          },
          { label: "Driver phone view", href: "/fleet/driver", icon: Truck },
        ],
      },
      {
        label: "Vendor Management",
        href: "/vendors",
        icon: Truck,
        children: [
          { label: "Vendor aliases", href: "/vendor-aliases", icon: Tags },
          { label: "Vendor portal", href: "/vendor-portal", icon: UsersRound },
        ],
      },
      { label: "Warehouse", href: "/warehouse", icon: FolderOpen },
    ],
  },
  {
    title: "Finance",
    items: [
      {
        label: "Procurement",
        href: "/purchase-orders",
        icon: BriefcaseBusiness,
        children: [
          {
            label: "Purchase orders",
            href: "/purchase-orders",
            icon: BriefcaseBusiness,
          },
          { label: "Goods received", href: "/grns", icon: Check },
          {
            label: "Financial notes",
            href: "/financial-notes",
            icon: ScrollText,
          },
        ],
      },
      {
        label: "Invoices & Billing",
        href: "/invoices",
        icon: Files,
        count: "total_invoices",
        children: [
          {
            label: "Customer invoices",
            href: "/fleet/customer-invoices",
            icon: ReceiptIndianRupee,
          },
          {
            label: "Ready to Bill",
            href: "/fleet/ready-to-bill",
            icon: FileCheck2,
          },
          {
            label: "AR Automation",
            href: "/fleet/ar-automation",
            icon: ReceiptIndianRupee,
          },
          { label: "Email intake", href: "/email-intake", icon: Mail },
          { label: "Duplicate review", href: "/duplicates", icon: Files },
          { label: "Bulk actions", href: "/bulk-actions", icon: Check },
          {
            label: "Invoice exceptions",
            href: "/exceptions",
            icon: CircleAlert,
            count: "exceptions",
            alert: true,
            children: [
              { label: "Follow-up drafts", href: "/follow-ups", icon: Send },
              { label: "SLA rules", href: "/sla-rules", icon: Clock3 },
            ],
          },
        ],
      },
      {
        label: "Expenses & Advances",
        href: "/fleet/driver-advances",
        icon: ReceiptIndianRupee,
        children: [
          {
            label: "Freight reconciliation",
            href: "/fleet/freight-reconciliation",
            icon: Files,
          },
        ],
      },
      { label: "Settlements", href: "/settlements", icon: ReceiptIndianRupee },
      { label: "Accounting", href: "/accounting", icon: ScrollText },
      {
        label: "Banking & Payments",
        href: "/payments",
        icon: CreditCard,
        children: [
          {
            label: "Bank reconciliation",
            href: "/bank-reconciliation",
            icon: ReceiptIndianRupee,
          },
        ],
      },
      {
        label: "Profitability",
        href: "/fleet/revenue-leakage",
        icon: ChartNoAxesColumn,
        children: [
          {
            label: "Trip profitability",
            href: "/fleet/trip-reports",
            icon: ChartNoAxesColumn,
          },
        ],
      },
    ],
  },
  {
    title: "Business Management",
    items: [
      {
        label: "Documents",
        href: "/fleet/documents",
        icon: FolderOpen,
        children: [
          {
            label: "Truck documents",
            href: "/fleet/truck-documents",
            icon: FileCheck2,
          },
        ],
      },
      { label: "Compliance", href: "/compliance", icon: ShieldCheck },
      {
        label: "HR & Payroll",
        href: "/fleet/driver-salaries",
        icon: UsersRound,
        children: [
          {
            label: "Driver pay setup",
            href: "/fleet/finance-settings",
            icon: Settings2,
          },
        ],
      },
      {
        label: "Approvals",
        href: "/approvals",
        icon: FileCheck2,
        count: "pending_approvals",
        children: [
          { label: "Approval rules", href: "/approval-rules", icon: Workflow },
        ],
      },
      {
        label: "Reports & Analytics",
        href: "/reports",
        icon: ChartNoAxesColumn,
        children: [
          {
            label: "Operational reports",
            href: "/fleet/operational-reports",
            icon: ChartNoAxesColumn,
          },
        ],
      },
      {
        label: "AI Assistant",
        href: "/ai-copilot",
        icon: Sparkles,
        children: [
          { label: "Chatbot", href: chatbotPath, icon: MessageCircle },
          { label: "AI review", href: "/ai-review", icon: Sparkles },
        ],
      },
    ],
  },
  {
    title: "Administration",
    items: [
      {
        label: "Master Data",
        href: "/branches",
        icon: BriefcaseBusiness,
        children: [
          { label: "Users & roles", href: "/users", icon: UsersRound },
          { label: "Custom fields", href: "/custom-fields", icon: Files },
        ],
      },
      {
        label: "Integrations",
        href: "/integrations",
        icon: Plug,
        children: [
          { label: "WhatsApp", href: "/whatsapp", icon: MessageCircle },
        ],
      },
      {
        label: "Settings",
        href: "/settings",
        icon: Settings2,
        children: [
          { label: "Billing & plan", href: "/billing", icon: CreditCard },
          { label: "Notifications", href: "/notifications", icon: Bell },
          { label: "Fleet reminders", href: "/fleet/settings", icon: Clock3 },
        ],
      },
      { label: "Audit Logs", href: "/audit", icon: Activity },
    ],
  },
];

const sidebarSurface = {
  "--rail-base": "#FAF9F5",
  "--rail-text": "#20372B",
  "--rail-muted": "#53685C",
  "--rail-accent": "#174C35",
  "--rail-line": "#DDE5DC",
  "--rail-hover": "#F0F3EC",
  "--rail-highlight": "#16734A",
  bgcolor: "var(--rail-base)",
  backgroundImage:
    "linear-gradient(160deg, #F0F4EB 0%, var(--rail-base) 250px)",
  color: "var(--rail-text)",
  fontFamily: "var(--font-sans)",
  "& :focus-visible, & .Mui-focusVisible": {
    outline: "2px solid var(--rail-highlight)",
    outlineOffset: -2,
  },
};

const sidebarControl = {
  color: "var(--rail-muted)",
  borderRadius: 1.5,
  "&:hover": { color: "var(--rail-text)", bgcolor: "var(--rail-hover)" },
};

const sidebarSectionTitle = {
  bgcolor: "transparent",
  color: "var(--rail-muted)",
  px: 1.25,
  mb: 0.5,
  fontFamily: "var(--font-industrial)",
  fontSize: ".6875rem",
  fontWeight: 700,
  lineHeight: "24px",
  textTransform: "uppercase",
  letterSpacing: ".11em",
};

const navbarControl = {
  minHeight: 44,
  borderRadius: 1.5,
  border: "1px solid #DDE5DC",
  bgcolor: "#FFFFFF",
  color: "#20372B",
  '&:hover, &[aria-expanded="true"]': {
    bgcolor: "#E2F0E5",
    borderColor: "#C7DFCD",
  },
};

const workspaceSelectStyle = {
  appearance: "none",
  pr: 3,
  backgroundImage:
    "linear-gradient(45deg, transparent 50%, var(--rail-muted, #526659) 50%), linear-gradient(135deg, var(--rail-muted, #526659) 50%, transparent 50%)",
  backgroundPosition: "right 12px center, right 8px center",
  backgroundSize: "4px 4px",
  backgroundRepeat: "no-repeat",
  "& option": { bgcolor: "var(--brand-surface)", color: "var(--brand-text)" },
};

function NavItemComponent({
  item,
  pathname,
  t,
  nested,
  collapsed,
  openItems,
  setOpenItems,
  onNavigate,
  router,
  navigationId,
  summary,
  access,
  setSearch,
}: {
  item: NavItem;
  pathname: string;
  t: ReturnType<typeof useLanguage>["t"];
  nested: boolean;
  collapsed: boolean;
  openItems: Set<string>;
  setOpenItems: (items: Set<string>) => void;
  onNavigate?: () => void;
  router: ReturnType<typeof useRouter>;
  navigationId: string;
  summary: Summary | null;
  access: Profile | null;
  setSearch: (value: string) => void;
}) {
  const Icon = item.icon;
  const active = pathname === item.href;
  const branchActive =
    !active &&
    Boolean(
      item.children?.some(function contains(child): boolean {
        return (
          pathname === child.href || Boolean(child.children?.some(contains))
        );
      }),
    );
  const count = item.count ? summary?.[item.count] : undefined;
  const childId = `${navigationId}-${item.href.replace(/[^a-zA-Z0-9]/g, "-")}`;

  const link = (
    <ListItemButton
      component={Link}
      href={item.href}
      prefetch={false}
      onClick={() => {
        setSearch("");
        onNavigate?.();
      }}
      onPointerDown={() => router.prefetch(item.href)}
      onMouseEnter={() => router.prefetch(item.href)}
      onFocus={() => router.prefetch(item.href)}
      selected={active}
      aria-label={collapsed ? t(item.label) : undefined}
      aria-current={pathname === item.href ? "page" : undefined}
      sx={{
        borderRadius: 1.25,
        minHeight: nested ? 37 : 42,
        py: 0.5,
        px: collapsed ? 0.5 : 1.125,
        gap: 1.25,
        justifyContent: collapsed ? "center" : "flex-start",
        color:
          active || branchActive
            ? "var(--rail-accent)"
            : nested
              ? "var(--rail-muted)"
              : "var(--rail-text)",
        "&:hover, &.Mui-selected, &.Mui-selected:hover": {
          bgcolor: "transparent",
        },
      }}
    >
      <ListItemIcon
        sx={{
          minWidth: collapsed ? 0 : 20,
          flexShrink: 0,
          color:
            active || branchActive
              ? "var(--rail-highlight)"
              : "var(--rail-muted)",
        }}
      >
        <Icon
          size={nested && !collapsed ? 16 : 19}
          strokeWidth={active ? 2.25 : 1.75}
        />
      </ListItemIcon>
      {!collapsed && (
        <ListItemText
          primary={t(item.label)}
          sx={{ my: 0 }}
          slotProps={{
            primary: {
              sx: {
                fontFamily: "var(--font-sans)",
                fontSize: nested ? ".875rem" : "1rem",
                lineHeight: 1.3,
                fontWeight: active || branchActive ? 700 : 500,
                overflowWrap: "anywhere",
              },
            },
          }}
        />
      )}
      {!collapsed && typeof count === "number" && count > 0 && (
        <Chip
          label={count}
          size="small"
          sx={{
            height: 22,
            flexShrink: 0,
            fontSize: ".75rem",
            fontWeight: 700,
            fontVariantNumeric: "tabular-nums",
            fontFamily: "var(--font-mono)",
            bgcolor: item.alert ? "#F7E6DF" : "#E9EFE5",
            color: item.alert ? "#8A372C" : "var(--rail-accent)",
            "& .MuiChip-label": { px: 0.75 },
          }}
        />
      )}
    </ListItemButton>
  );

  return (
    <UiBox key={`${item.href}-${item.label}`}>
      <UiBox
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 0.25,
          position: "relative",
          mb: 0.25,
          border: "1px solid",
          borderColor: active ? "#C7DFCD" : "transparent",
          borderRadius: 1.5,
          bgcolor: active
            ? "#E2F0E5"
            : branchActive
              ? "#F0F5ED"
              : "transparent",
          "&:hover": { bgcolor: active ? "#D9EBDD" : "var(--rail-hover)" },
          ...(active && {
            "&::before": {
              content: '""',
              position: "absolute",
              left: -1,
              top: "30%",
              bottom: "30%",
              width: 3,
              borderRadius: 2,
              bgcolor: "var(--rail-highlight)",
              pointerEvents: "none",
            },
          }),
        }}
      >
        <UiBox className="min-w-0 flex-1">
          <Tooltip
            title={collapsed ? t(item.label) : ""}
            placement="right"
            arrow
          >
            {link}
          </Tooltip>
        </UiBox>
        {item.children && (
          <Tooltip
            title={`${openItems.has(item.label) ? "Close" : "Open"} ${item.label}`}
          >
            <IconButton
              size="small"
              sx={{
                ...sidebarControl,
                width: collapsed ? 20 : 32,
                height: 36,
                p: 0,
                flexShrink: 0,
                ...(collapsed && {
                  position: "absolute",
                  insetInlineEnd: 0,
                  top: "50%",
                  transform: "translateY(-50%)",
                }),
              }}
              type="button"
              aria-label={t("{value1} {value2} sub-features", {
                value1: t(openItems.has(item.label) ? "Close" : "Open"),
                value2: t(item.label),
              })}
              aria-expanded={openItems.has(item.label)}
              aria-controls={childId}
              onClick={() => {
                const next = new Set(openItems);
                if (next.has(item.label)) next.delete(item.label);
                else next.add(item.label);
                setOpenItems(next);
                try {
                  authStorage.setItem(
                    "kriyopay_navigation_open_groups",
                    JSON.stringify([...next]),
                  );
                } catch {
                  /* ignore */
                }
              }}
            >
              <ChevronDown
                size={collapsed ? 12 : 15}
                style={{
                  transition: "transform 140ms",
                  transform: openItems.has(item.label)
                    ? "rotate(0)"
                    : "rotate(-90deg)",
                }}
              />
            </IconButton>
          </Tooltip>
        )}
      </UiBox>
      {item.children && (
        <Collapse
          in={openItems.has(item.label)}
          timeout="auto"
          unmountOnExit
          id={childId}
        >
          <List
            component="div"
            disablePadding
            sx={{
              my: 0.25,
              ...(collapsed
                ? { boxShadow: "inset 1px 0 var(--rail-line)" }
                : {
                    ml: 1.5,
                    pl: 0.75,
                    borderLeft: "1px solid var(--rail-line)",
                  }),
            }}
          >
            {item.children.map((child) => (
              <NavItemComponent
                key={`${child.href}-${child.label}`}
                item={child}
                pathname={pathname}
                t={t}
                nested={true}
                collapsed={collapsed}
                openItems={openItems}
                setOpenItems={setOpenItems}
                onNavigate={onNavigate}
                router={router}
                navigationId={navigationId}
                summary={summary}
                access={access}
                setSearch={setSearch}
              />
            ))}
          </List>
        </Collapse>
      )}
    </UiBox>
  );
}

const NavItemMemo = memo(NavItemComponent);

function WorkspaceNav({
  pathname,
  summary,
  collapsed,
  access,
  onNavigate,
}: {
  access: Profile | null;
  pathname: string;
  summary: Summary | null;
  collapsed: boolean;
  onNavigate?: () => void;
}) {
  const { t } = useLanguage();
  const router = useRouter();
  const [search, setSearch] = useState("");
  const navigationId = useId();

  const expandedForPath = useCallback(() => {
    const matches = (href: string) =>
      pathname === href || (href !== "/" && pathname.startsWith(`${href}/`));
    const collectOpenGroups = (item: NavItem): string[] => {
      const descendants = item.children?.flatMap(collectOpenGroups) || [];
      return [
        ...(item.children && (matches(item.href) || descendants.length)
          ? [item.label]
          : []),
        ...descendants,
      ];
    };
    return new Set(
      NAV_GROUPS.flatMap((group) => group.items.flatMap(collectOpenGroups)),
    );
  }, [pathname]);

  const [openItems, setOpenItems] = useState(
    () => new Set([...expandedForPath(), "AI Assistant"]),
  );

  useEffect(() => {
    let saved: string[] = [];
    try {
      const stored: unknown = JSON.parse(
        authStorage.getItem("kriyopay_navigation_open_groups") || "[]",
      );
      if (Array.isArray(stored))
        saved = stored.filter(
          (item): item is string => typeof item === "string",
        );
    } catch {
      /* Ignore a malformed saved preference. */
    }
    setOpenItems(
      (current) => new Set([...current, ...saved, ...expandedForPath()]),
    );
  }, [expandedForPath]);

  const visibleGroups = useMemo(
    () =>
      NAV_GROUPS.map((group) => ({
        ...group,
        items: filterNavigation(group.items, access),
      })).filter((group) => group.items.length),
    [access],
  );

  const query = collapsed ? "" : search.trim().toLowerCase();

  const matchingItems = useCallback(
    (items: NavItem[]): NavItem[] => {
      return items.flatMap((item) => [
        ...([item.label, t(item.label)].some((label) =>
          label.toLowerCase().includes(query),
        )
          ? [{ ...item, children: undefined }]
          : []),
        ...matchingItems(item.children || []),
      ]);
    },
    [query, t],
  );

  const matches = useMemo(
    () =>
      query ? matchingItems(visibleGroups.flatMap((group) => group.items)) : [],
    [query, visibleGroups, matchingItems],
  );

  return (
    <>
      {!collapsed && (
        <UiBox sx={{ flexShrink: 0, pb: 1.25 }}>
          <TextField
            fullWidth
            size="small"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder={t("Find a page")}
            slotProps={{
              htmlInput: { "aria-label": "Find a page" },
              input: {
                startAdornment: (
                  <InputAdornment
                    position="start"
                    sx={{ color: "var(--rail-muted)" }}
                  >
                    <Search size={17} />
                  </InputAdornment>
                ),
                endAdornment: search ? (
                  <InputAdornment position="end">
                    <IconButton
                      size="small"
                      sx={sidebarControl}
                      aria-label={t("Clear page search")}
                      onClick={() => setSearch("")}
                    >
                      <X size={15} />
                    </IconButton>
                  </InputAdornment>
                ) : undefined,
              },
            }}
            sx={{
              "& .MuiInputBase-root": {
                fontSize: ".9375rem",
                minHeight: 42,
                borderRadius: 1.5,
                bgcolor: "#FFFFFF",
                color: "var(--rail-text)",
              },
              "& input": {
                py: 1,
                "&::placeholder": { color: "var(--rail-muted)", opacity: 1 },
              },
              "& .MuiOutlinedInput-notchedOutline": {
                borderColor: "var(--rail-line)",
              },
              "& .MuiOutlinedInput-root:hover .MuiOutlinedInput-notchedOutline":
                { borderColor: "#668E77" },
              "& .MuiOutlinedInput-root.Mui-focused .MuiOutlinedInput-notchedOutline":
                { borderColor: "var(--rail-highlight)" },
            }}
          />
        </UiBox>
      )}
      <List
        component="nav"
        aria-label={t("Workspace navigation")}
        disablePadding
        sx={{
          "--scrollbar-size": "8px",
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          scrollbarGutter: collapsed ? "stable both-edges" : undefined,
          pb: 1,
        }}
      >
        {query ? (
          <UiSection aria-label={t("Matching pages")}>
            {matches.length ? (
              matches.map((item) => (
                <NavItemMemo
                  key={`${item.href}-${item.label}`}
                  item={item}
                  pathname={pathname}
                  t={t}
                  nested={false}
                  collapsed={collapsed}
                  openItems={openItems}
                  setOpenItems={setOpenItems}
                  onNavigate={onNavigate}
                  router={router}
                  navigationId={navigationId}
                  summary={summary}
                  access={access}
                  setSearch={setSearch}
                />
              ))
            ) : (
              <UiBox
                role="status"
                sx={{
                  px: 1.25,
                  py: 1.5,
                  fontSize: ".875rem",
                  color: "var(--rail-muted)",
                }}
              >
                {t("No matching pages")}
              </UiBox>
            )}
          </UiSection>
        ) : (
          <>
            {visibleGroups.map((group) => (
              <UiBox
                component="section"
                key={group.title}
                sx={{
                  "&:not(:first-of-type)": {
                    mt: 1.25,
                    pt: 1,
                    borderTop: "1px solid var(--rail-line)",
                  },
                }}
              >
                {!collapsed && (
                  <ListSubheader
                    component="div"
                    disableSticky
                    sx={sidebarSectionTitle}
                  >
                    {t(group.title)}
                  </ListSubheader>
                )}
                {group.items.map((item) => (
                  <NavItemMemo
                    key={`${item.href}-${item.label}`}
                    item={item}
                    pathname={pathname}
                    t={t}
                    nested={false}
                    collapsed={collapsed}
                    openItems={openItems}
                    setOpenItems={setOpenItems}
                    onNavigate={onNavigate}
                    router={router}
                    navigationId={navigationId}
                    summary={summary}
                    access={access}
                    setSearch={setSearch}
                  />
                ))}
              </UiBox>
            ))}
          </>
        )}
      </List>
    </>
  );
}

const WorkspaceNavMemo = memo(WorkspaceNav);

export function WorkspaceShell({ children }: { children: React.ReactNode }) {
  const { t } = useLanguage();
  const pathname = usePathname();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [accessError, setAccessError] = useState("");
  const [workspaces, setWorkspaces] = useState<WorkspaceChoice[]>([]);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [savedWorkspaceKey, setSavedWorkspaceKey] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [profileAnchor, setProfileAnchor] = useState<HTMLButtonElement | null>(
    null,
  );
  const profileMenuId = useId();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  const hidden =
    pathname === "/login" ||
    pathname === "/admin-login" ||
    pathname === "/admin-mfa" ||
    pathname === "/signup" ||
    pathname === "/forgot-password" ||
    pathname === "/reset-password" ||
    pathname === "/integrations/gmail/callback" ||
    pathname.startsWith("/portal/") ||
    pathname.startsWith("/invite/") ||
    pathname.startsWith("/admin-console");

  useEffect(() => {
    setSavedWorkspaceKey(workspaceKey());
    setSidebarCollapsed(
      authStorage.getItem("kriyopay_sidebar_collapsed") === "true",
    );
    if (hidden || !accessToken()) return;
    apiFetch("/auth/workspaces")
      .then(async (workspacesResponse) => {
        if (workspacesResponse.ok)
          setWorkspaces(await workspacesResponse.json());
      })
      .catch(() => {});
  }, [hidden]);

  useEffect(() => {
    if (hidden || !accessToken()) {
      setProfile(null);
      return;
    }
    let active = true;
    let loading = false;
    let lastSummary = 0;
    const refreshAccess = async () => {
      if (loading) return;
      loading = true;
      try {
        const [response, summaryResponse] = await Promise.all([
          apiFetch("/auth/me"),
          Date.now() - lastSummary > 60000
            ? apiFetch("/dashboard/summary?compact=1")
            : Promise.resolve(null),
        ]);
        if (summaryResponse?.ok && active) {
          setSummary(await summaryResponse.json());
          lastSummary = Date.now();
        }
        const next = response.ok ? ((await response.json()) as Profile) : null;
        if (active) {
          setProfile(next);
          setAccessError(
            response.ok
              ? ""
              : "Your workspace access is unavailable. Contact your company administrator.",
          );
        }
      } catch {
        // Keep the last known menu during network outages; APIs still enforce access.
      } finally {
        loading = false;
      }
    };
    void refreshAccess();
    const whenVisible = () => {
      if (!document.hidden) void refreshAccess();
    };
    window.addEventListener("focus", refreshAccess);
    window.addEventListener("kriyopay:access-check", refreshAccess);
    document.addEventListener("visibilitychange", whenVisible);
    const timer = window.setInterval(() => {
      if (!document.hidden) void refreshAccess();
    }, 30000);
    return () => {
      active = false;
      window.removeEventListener("focus", refreshAccess);
      window.removeEventListener("kriyopay:access-check", refreshAccess);
      document.removeEventListener("visibilitychange", whenVisible);
      window.clearInterval(timer);
    };
  }, [hidden]);

  useEffect(() => {
    if (!menuOpen) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenuOpen(false);
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [menuOpen]);

  function logout() {
    const refresh = authStorage.getItem("kriyopay_refresh") || "";
    void apiFetch("/auth/logout", {
      method: "POST",
      body: JSON.stringify({ refresh }),
    });
    ["kriyopay_access", "kriyopay_refresh", "kriyopay_workspace"].forEach(
      (key) => authStorage.removeItem(key),
    );
    window.location.assign("/login");
  }

  function switchWorkspace(key: string) {
    if (!key || key === workspaceKey()) return;
    authStorage.setItem("kriyopay_workspace", key);
    window.location.reload();
  }

  function toggleSidebar() {
    setSidebarCollapsed((current) => {
      const next = !current;
      authStorage.setItem("kriyopay_sidebar_collapsed", String(next));
      return next;
    });
  }

  const getBreadcrumbPaths = useCallback((items: NavItem[]): string[] => {
    return items.flatMap((item) => [
      item.href,
      ...getBreadcrumbPaths(item.children || []),
    ]);
  }, []);

  const breadcrumbPaths = useMemo(
    () =>
      NAV_GROUPS.flatMap((group) =>
        getBreadcrumbPaths(filterNavigation(group.items, profile)),
      ),
    [profile, getBreadcrumbPaths],
  );

  if (hidden) return <>{children}</>;

  const userName =
    profile?.name || profile?.email?.split("@")[0] || "Workspace member";
  const initials =
    userName
      .split(/[\s@._-]+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((item) => item[0].toUpperCase())
      .join("") || "KP";
  const roleLabel = profile?.role
    .toLowerCase()
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());

  const closeProfile = () => setProfileAnchor(null);

  const workspaceName = profile?.tenant || "Your workspace";
  const selectedWorkspaceKey = profile?.workspace_key || savedWorkspaceKey;
  const workspaceInitials = workspaceName
    .split(/\s+/)
    .slice(0, 2)
    .map((word) => word.charAt(0).toUpperCase())
    .join("");

  const workspaceAvatar = (
    <Avatar
      aria-hidden
      sx={{
        width: 40,
        height: 40,
        flexShrink: 0,
        borderRadius: 1.5,
        bgcolor: "#234A37",
        color: "#FFFFFF",
        fontFamily: "var(--font-industrial)",
        fontSize: ".875rem",
        fontWeight: 700,
      }}
    >
      {workspaceInitials}
    </Avatar>
  );

  const workspaceCard = (
    <UiBox
      sx={{
        p: 1.5,
        borderRadius: 2,
        background: "linear-gradient(120deg, #FFFFFF, #F6F8F1)",
        border: "1px solid var(--rail-line)",
        boxShadow: "0 2px 6px rgba(32, 55, 43, .05)",
      }}
    >
      <UiBox
        sx={{ display: "flex", alignItems: "center", gap: 1.25, minWidth: 0 }}
      >
        {workspaceAvatar}
        <UiBox sx={{ minWidth: 0 }}>
          <UiBox
            component="span"
            sx={{
              display: "block",
              fontSize: ".75rem",
              fontWeight: 600,
              color: "var(--rail-muted)",
              mb: 0.25,
              fontFamily: "var(--font-industrial)",
            }}
          >
            {t("Current workspace")}
          </UiBox>
          <UiBox
            component="strong"
            className="line-clamp-2"
            title={workspaceName}
            sx={{
              fontSize: ".9375rem",
              lineHeight: 1.25,
              fontWeight: 700,
              overflowWrap: "anywhere",
              fontFamily: "var(--font-sans)",
            }}
          >
            {workspaceName}
          </UiBox>
        </UiBox>
      </UiBox>
      {workspaces.length > 1 && (
        <UiBox
          component="label"
          sx={{
            display: "block",
            mt: 1.25,
            fontSize: ".8125rem",
            fontWeight: 500,
            color: "var(--rail-muted)",
            fontFamily: "var(--font-sans)",
          }}
        >
          {t("Switch workspace")}
          <UiBox
            component="select"
            value={selectedWorkspaceKey}
            onChange={(event) => switchWorkspace(event.currentTarget.value)}
            sx={{
              mt: 0.5,
              width: "100%",
              borderRadius: 1,
              border: "1px solid var(--rail-line)",
              bgcolor: "var(--rail-base)",
              color: "var(--rail-text)",
              pl: 1,
              py: 0.75,
              fontSize: ".875rem",
              fontFamily: "var(--font-sans)",
              ...workspaceSelectStyle,
            }}
          >
            {workspaces.map((item) => (
              <option key={item.workspace_key} value={item.workspace_key}>
                {item.tenant}
              </option>
            ))}
          </UiBox>
        </UiBox>
      )}
    </UiBox>
  );

  const wordmark = (
    <Image
      src="/kriyotech-logistics-wordmark.png"
      alt="KriyoTech"
      width={160}
      height={42}
      className="block h-auto w-40 max-w-full"
      priority
    />
  );
  const sidebarWidth = sidebarCollapsed ? "5rem" : "17.5rem";

  return (
    <WorkspaceAccessContext.Provider value={profile}>
      <UiBox
        sx={{
          "--workspace-navbar-height": { xs: "60px", sm: "68px" },
          pl: { lg: sidebarWidth },
        }}
        className="min-h-screen transition-[padding] duration-200 motion-reduce:transition-none"
      >
        <Drawer
          variant="permanent"
          sx={{
            display: { xs: "none", lg: "block" },
            "& .MuiDrawer-paper": {
              ...sidebarSurface,
              width: sidebarWidth,
              boxSizing: "border-box",
              overflow: "hidden",
              pt: 1.5,
              pb: 0.5,
              px: sidebarCollapsed ? 0.75 : 1.5,
              borderRight: "1px solid var(--rail-line)",
              transition: "width 200ms",
              "@media (prefers-reduced-motion: reduce)": { transition: "none" },
            },
          }}
        >
          <UiBox sx={{ flexShrink: 0, mb: 1.5 }}>
            <UiBox
              sx={{
                display: "flex",
                alignItems: "center",
                justifyContent: sidebarCollapsed ? "center" : "space-between",
                gap: 1,
                minHeight: 48,
                mb: 1.5,
                pl: sidebarCollapsed ? 0 : 0.5,
              }}
            >
              <Link
                href="/"
                aria-label={t("KriyoTech overview")}
                className="block min-w-0 rounded-md"
              >
                {sidebarCollapsed ? (
                  <UiBox
                    sx={{
                      width: 40,
                      height: 40,
                      borderRadius: 1.5,
                      overflow: "hidden",
                    }}
                  >
                    <Image
                      src="/kriyotech-monogram-ivory.jpg"
                      alt="KriyoTech"
                      width={40}
                      height={40}
                      className="block"
                    />
                  </UiBox>
                ) : (
                  wordmark
                )}
              </Link>
              {!sidebarCollapsed && (
                <Tooltip title={t("Collapse sidebar")}>
                  <IconButton
                    type="button"
                    size="small"
                    aria-label={t("Collapse sidebar")}
                    onClick={toggleSidebar}
                    sx={{
                      ...sidebarControl,
                      width: 36,
                      height: 36,
                      flexShrink: 0,
                      border: "1px solid var(--rail-line)",
                    }}
                  >
                    <PanelLeftClose size={18} />
                  </IconButton>
                </Tooltip>
              )}
            </UiBox>
            {sidebarCollapsed ? (
              <UiBox className="flex justify-center" title={workspaceName}>
                {workspaceAvatar}
              </UiBox>
            ) : (
              workspaceCard
            )}
          </UiBox>
          {sidebarCollapsed && (
            <Tooltip title={t("Expand sidebar")} placement="right">
              <IconButton
                type="button"
                onClick={toggleSidebar}
                aria-label={t("Expand sidebar")}
                sx={{
                  ...sidebarControl,
                  alignSelf: "center",
                  width: 40,
                  height: 40,
                  mb: 1,
                  flexShrink: 0,
                }}
              >
                <PanelLeftOpen size={18} />
              </IconButton>
            </Tooltip>
          )}
          <WorkspaceNavMemo
            access={profile}
            pathname={pathname}
            summary={summary}
            collapsed={sidebarCollapsed}
          />
        </Drawer>
        <AppBar
          component="header"
          position="sticky"
          color="inherit"
          elevation={0}
          sx={{
            bgcolor: "#FAF9F5",
            backgroundImage: "linear-gradient(105deg, #FAF9F5, #FFFFFF 72%)",
            borderBottom: "1px solid #DDE5DC",
            boxShadow: "0 2px 8px rgba(32, 55, 43, .04)",
            fontFamily: "var(--font-sans)",
            "& :focus-visible, & .Mui-focusVisible": {
              outline: "2px solid var(--brand-green)",
              outlineOffset: 2,
            },
          }}
        >
          <Toolbar
            disableGutters
            sx={{
              height: "calc(var(--workspace-navbar-height) - 1px)",
              minHeight: { xs: 0, sm: 0 },
              px: { xs: 1.25, sm: 2.5, lg: 3 },
              gap: { xs: 1, sm: 2 },
              justifyContent: "space-between",
            }}
          >
            <UiBox
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 1.25,
                flex: 1,
                minWidth: 0,
              }}
            >
              <Tooltip title={menuOpen ? t("Close menu") : t("Open menu")}>
                <IconButton
                  type="button"
                  size="small"
                  aria-label={
                    menuOpen
                      ? t("Close navigation menu")
                      : t("Open navigation menu")
                  }
                  aria-expanded={menuOpen}
                  aria-controls={menuOpen ? "mobile-workspace-menu" : undefined}
                  onClick={() => setMenuOpen((open) => !open)}
                  sx={{
                    ...navbarControl,
                    display: { xs: "inline-flex", lg: "none" },
                    flexShrink: 0,
                    width: 44,
                  }}
                >
                  {menuOpen ? <X size={19} /> : <Menu size={19} />}
                </IconButton>
              </Tooltip>
              <ProductBreadcrumbs compact allowedPaths={breadcrumbPaths} />
            </UiBox>
            <UiBox
              sx={{
                display: "flex",
                alignItems: "center",
                flexShrink: 0,
                gap: { xs: 0.75, sm: 1.25 },
              }}
            >
              {sidebarCollapsed && profile?.tenant && (
                <UiBox
                  sx={{
                    ...navbarControl,
                    display: { xs: "none", lg: "flex" },
                    alignItems: "center",
                    gap: 0.75,
                    px: 1.25,
                    fontSize: ".875rem",
                    fontWeight: 600,
                    fontFamily: "var(--font-industrial)",
                  }}
                >
                  <BriefcaseBusiness size={17} aria-hidden />
                  {workspaces.length > 1 ? (
                    <UiBox
                      component="select"
                      aria-label={t("Switch workspace")}
                      value={selectedWorkspaceKey}
                      onChange={(event) =>
                        switchWorkspace(event.currentTarget.value)
                      }
                      sx={{
                        maxWidth: 160,
                        minHeight: 42,
                        font: "inherit",
                        color: "inherit",
                        bgcolor: "transparent",
                        ...workspaceSelectStyle,
                      }}
                    >
                      {workspaces.map((item) => (
                        <option
                          key={item.workspace_key}
                          value={item.workspace_key}
                        >
                          {item.tenant}
                        </option>
                      ))}
                    </UiBox>
                  ) : (
                    <UiBox
                      component="span"
                      className="max-w-40 truncate"
                      title={workspaceName}
                    >
                      {workspaceName}
                    </UiBox>
                  )}
                </UiBox>
              )}
              <BranchSwitcher />
              <LanguagePicker />
              <NotificationBell access={profile} />
              {profile && (
                <>
                  <Tooltip title={userName}>
                    <ButtonBase
                      type="button"
                      id={`${profileMenuId}-button`}
                      aria-label={t("Open profile menu for {value1}", {
                        value1: String(userName),
                      })}
                      aria-haspopup="menu"
                      aria-expanded={Boolean(profileAnchor)}
                      aria-controls={profileAnchor ? profileMenuId : undefined}
                      onClick={(event) => setProfileAnchor(event.currentTarget)}
                      sx={{
                        ...navbarControl,
                        minWidth: 44,
                        p: 0.5,
                        pr: { xs: 0.5, sm: 1.25 },
                        gap: 1,
                        textAlign: "left",
                        fontFamily: "var(--font-sans)",
                        borderColor: "transparent",
                        bgcolor: "transparent",
                        '&:hover, &[aria-expanded="true"]': {
                          bgcolor: "#F0F3EC",
                          borderColor: "#DDE5DC",
                        },
                      }}
                    >
                      <Avatar
                        aria-hidden
                        sx={{
                          width: 34,
                          height: 34,
                          borderRadius: 1.25,
                          bgcolor: "#234A37",
                          color: "#FFFFFF",
                          fontFamily: "var(--font-industrial)",
                          fontSize: ".8125rem",
                          fontWeight: 700,
                        }}
                      >
                        {initials}
                      </Avatar>
                      <UiBox
                        component="span"
                        sx={{
                          display: { xs: "none", sm: "grid" },
                          maxWidth: 144,
                          lineHeight: 1.2,
                        }}
                      >
                        <UiBox
                          component="strong"
                          className="truncate"
                          sx={{
                            fontSize: ".875rem",
                            fontWeight: 700,
                            fontFamily: "var(--font-sans)",
                          }}
                        >
                          {userName}
                        </UiBox>
                        {roleLabel && (
                          <UiBox
                            component="span"
                            className="truncate"
                            sx={{
                              color: "#526659",
                              fontSize: ".75rem",
                              mt: 0.25,
                              fontFamily: "var(--font-sans)",
                            }}
                          >
                            {t(roleLabel)}
                          </UiBox>
                        )}
                      </UiBox>
                      <UiBox
                        component="span"
                        sx={{
                          display: { xs: "none", sm: "flex" },
                          color: "#526659",
                        }}
                      >
                        <ChevronDown size={15} aria-hidden />
                      </UiBox>
                    </ButtonBase>
                  </Tooltip>
                  <MenuListPopover
                    anchorEl={profileAnchor}
                    open={Boolean(profileAnchor)}
                    onClose={closeProfile}
                    anchorOrigin={{ vertical: "bottom", horizontal: "right" }}
                    transformOrigin={{ vertical: "top", horizontal: "right" }}
                    slotProps={{
                      list: {
                        id: profileMenuId,
                        "aria-labelledby": `${profileMenuId}-button`,
                        sx: { p: 0.75 },
                      },
                      paper: {
                        sx: {
                          minWidth: 224,
                          maxWidth: 280,
                          mt: 1,
                          border: "1px solid var(--brand-border)",
                          borderRadius: 2,
                          boxShadow: "0 12px 32px rgba(31, 61, 43, .12)",
                        },
                      },
                    }}
                  >
                    <UiBox
                      sx={{
                        px: 1.25,
                        py: 1,
                        bgcolor: "#F0F4EB",
                        borderRadius: 1,
                      }}
                    >
                      <UiBox
                        component="strong"
                        className="block truncate text-sm"
                        sx={{ fontFamily: "var(--font-sans)" }}
                      >
                        {userName}
                      </UiBox>
                      <UiBox
                        className="truncate text-xs"
                        sx={{
                          color: "#526659",
                          mt: 0.25,
                          fontFamily: "var(--font-sans)",
                        }}
                      >
                        {profile.tenant}
                      </UiBox>
                    </UiBox>
                    <Divider sx={{ my: 0.5 }} />
                    {canShowNavigation("/settings", profile) && (
                      <MenuItem
                        component={Link}
                        href="/settings"
                        onClick={closeProfile}
                      >
                        <ListItemIcon>
                          <Settings2 size={16} />
                        </ListItemIcon>
                        <ListItemText>{t("Settings")}</ListItemText>
                      </MenuItem>
                    )}
                    <MenuItem
                      onClick={() => {
                        closeProfile();
                        logout();
                      }}
                    >
                      <ListItemIcon>
                        <LogOut size={16} />
                      </ListItemIcon>
                      <ListItemText>{t("Sign out")}</ListItemText>
                    </MenuItem>
                  </MenuListPopover>
                </>
              )}
            </UiBox>
          </Toolbar>
        </AppBar>
        <Drawer
          open={menuOpen}
          onClose={() => setMenuOpen(false)}
          anchor="right"
          sx={{ display: { lg: "none" } }}
          slotProps={{
            paper: {
              sx: {
                ...sidebarSurface,
                width: "min(88vw, 360px)",
                p: 2,
                overflow: "hidden",
              },
            },
          }}
        >
          <UiBox
            id="mobile-workspace-menu"
            aria-label={t("Mobile workspace menu")}
            sx={{
              display: "flex",
              flexDirection: "column",
              flex: 1,
              minHeight: 0,
            }}
          >
            <UiBox className="mb-3 flex shrink-0 items-center justify-between gap-3">
              <Link
                href="/"
                aria-label={t("KriyoTech overview")}
                onClick={() => setMenuOpen(false)}
                className="block min-w-0 rounded-md"
              >
                {wordmark}
              </Link>
              <IconButton
                type="button"
                aria-label={t("Close navigation menu")}
                onClick={() => setMenuOpen(false)}
                sx={{
                  ...sidebarControl,
                  width: 40,
                  height: 40,
                  border: "1px solid var(--rail-line)",
                }}
              >
                <X size={19} />
              </IconButton>
            </UiBox>
            <UiBox className="mb-3 shrink-0">{workspaceCard}</UiBox>
            <WorkspaceNavMemo
              access={profile}
              pathname={pathname}
              summary={summary}
              collapsed={false}
              onNavigate={() => setMenuOpen(false)}
            />
          </UiBox>
        </Drawer>
        {accessError || (profile && !canShowNavigation(pathname, profile)) ? (
          <UiBox
            role="status"
            sx={{
              m: 3,
              p: 4,
              border: "1px solid",
              borderColor: "divider",
              borderRadius: 3,
              bgcolor: "background.paper",
            }}
          >
            <ShieldCheck size={28} />
            <h1
              className="mt-4 text-xl font-semibold"
              style={{ fontFamily: "var(--font-display)" }}
            >
              {t("Access unavailable")}
            </h1>
            <p
              className="mt-2 text-sm text-slate-500"
              style={{ fontFamily: "var(--font-sans)" }}
            >
              {translateLabel(accessError, t) ||
                t(
                  "Your company's feature access or your role has changed. This page is no longer available to your account. Contact your company administrator if you need access.",
                )}
            </p>
            <p
              className="mt-2 text-xs text-slate-500"
              style={{ fontFamily: "var(--font-sans)" }}
            >
              {t(
                "Access refreshes automatically. If it is enabled again, this page will reopen.",
              )}
            </p>
          </UiBox>
        ) : (
          children
        )}
        {!accessError &&
          pathname !== chatbotPath &&
          profile &&
          canShowNavigation(chatbotPath, profile) && (
            <ChatbotLauncher
              key={profile.workspace_key}
              available={canUseChatbot(profile)}
            />
          )}
      </UiBox>
    </WorkspaceAccessContext.Provider>
  );
}
