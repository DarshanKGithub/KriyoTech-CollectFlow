"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage, translateLabel } from "@/components/language-provider";
import { ContentSkeleton } from "@/components/content-skeleton";
import { Alert, Box, Button, Chip, Typography } from "@mui/material";
import { useListPagination } from "@/components/list-pagination";
import { LiveData } from "@/components/live-data";
import NextLink from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  ClipboardList,
  Clock3,
  FileText,
  RefreshCw,
  Truck,
  Wallet,
  type LucideIcon,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
type QueueItem = {
  id: string;
  category: string;
  title: string;
  detail: string;
  href: string;
  due?: string | null;
  priority: number;
};
type RecordRow = Record<string, unknown>;
const rows = (value: unknown): RecordRow[] =>
  Array.isArray(value)
    ? (value as RecordRow[])
    : value &&
        typeof value === "object" &&
        Array.isArray(
          (
            value as {
              results?: unknown;
            }
          ).results,
        )
      ? (
          value as {
            results: RecordRow[];
          }
        ).results
      : [];
const display = (value: unknown) =>
  value == null || value === "" ? "" : String(value);
const countFormat = new Intl.NumberFormat("en-IN");
const dateFormat = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium" });
const dateTimeFormat = new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium",
  timeStyle: "short",
});
const rowLayout = {
  display: "grid",
  gridTemplateColumns: {
    xs: "minmax(0, 1fr) auto",
    md: "minmax(0, 1fr) minmax(112px, 20%) 88px",
  },
  alignItems: "center",
  columnGap: { xs: 1, sm: 2 },
  rowGap: 0.75,
  px: { xs: 1.5, sm: 2 },
};

function formatDueDate(value: string) {
  const dateOnly = /^\d{4}-\d{2}-\d{2}$/.test(value);
  const date = new Date(dateOnly ? `${value}T12:00:00` : value);
  if (!Number.isFinite(date.getTime())) return value;
  return (dateOnly ? dateFormat : dateTimeFormat).format(date);
}

function QueueMetric({
  label,
  count,
  icon: Icon,
  alert = false,
}: {
  label: string;
  count: number | null;
  icon: LucideIcon;
  alert?: boolean;
}) {
  return (
    <Box
      sx={{
        minWidth: 0,
        display: "flex",
        alignItems: "center",
        gap: { xs: 0.75, sm: 1.25 },
        p: { xs: 1, sm: 1.5 },
        border: "1px solid",
        borderColor: "divider",
        borderRadius: 2,
        bgcolor: "background.paper",
        boxShadow: "0 2px 6px #20372B08",
      }}
    >
      <Box
        sx={{
          display: { xs: "none", sm: "grid" },
          placeItems: "center",
          flexShrink: 0,
          width: 36,
          height: 36,
          borderRadius: 1,
          bgcolor: alert ? "#F8ECD9" : "#E8F1E8",
          color: alert ? "#794310" : "#234A37",
        }}
      >
        <Icon size={18} aria-hidden />
      </Box>
      <Box sx={{ minWidth: 0 }}>
        <Typography
          sx={{
            color: "#53685C",
            fontSize: ".8125rem",
            fontWeight: 600,
            lineHeight: 1.25,
          }}
        >
          {label}
        </Typography>
        <Typography
          sx={{
            mt: 0.25,
            fontSize: { xs: "1.125rem", sm: "1.5rem" },
            lineHeight: 1.15,
            fontWeight: 750,
            fontVariantNumeric: "tabular-nums",
          }}
        >
          {count === null ? "—" : countFormat.format(count)}
        </Typography>
      </Box>
    </Box>
  );
}

function QueueRow({ item }: { item: QueueItem }) {
  const { t } = useLanguage();
  const highPriority = item.priority === 1;
  const overdue = item.category === "Overdue payment";
  const Icon = item.href.startsWith("/fleet")
    ? Truck
    : overdue
      ? Wallet
      : item.href === "/approvals"
        ? ClipboardList
        : FileText;

  return (
    <Box
      component="li"
      sx={{
        ...rowLayout,
        py: 1.25,
        borderTop: "1px solid",
        borderColor: "divider",
        "&:hover, &:focus-within": { bgcolor: "#FAFCF8" },
      }}
    >
      <Box
        sx={{
          display: "flex",
          alignItems: "flex-start",
          minWidth: 0,
          gap: 1.25,
          gridColumn: { xs: "1 / -1", md: "auto" },
        }}
      >
        <Box
          sx={{
            display: "grid",
            placeItems: "center",
            width: 36,
            height: 36,
            flexShrink: 0,
            borderRadius: 1,
            bgcolor: highPriority ? "#F8ECD9" : "#E8F1E8",
            color: highPriority ? "#794310" : "#234A37",
          }}
        >
          <Icon size={17} aria-hidden />
        </Box>
        <Box sx={{ minWidth: 0 }}>
          <Typography
            component="h3"
            sx={{
              fontSize: ".9375rem",
              lineHeight: 1.35,
              fontWeight: 700,
              overflowWrap: "anywhere",
            }}
          >
            {translateLabel(item.title, t)}
          </Typography>
          <Typography
            sx={{
              mt: 0.25,
              color: "#53685C",
              fontSize: ".8125rem",
              overflowWrap: "anywhere",
            }}
          >
            {translateLabel(item.detail, t)}
          </Typography>
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 0.75,
              flexWrap: "wrap",
              mt: 0.75,
            }}
          >
            <Chip
              size="small"
              label={item.category}
              sx={{ bgcolor: "#EEF3EB", color: "#295440", fontWeight: 600 }}
            />
            {highPriority && (
              <Typography
                component="span"
                sx={{ fontSize: ".75rem", fontWeight: 700, color: "#794310" }}
              >
                {t("High priority")}
              </Typography>
            )}
          </Box>
        </Box>
      </Box>
      {item.due ? (
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            gap: 0.625,
            color: overdue ? "#8A372C" : "#53685C",
            minWidth: 0,
          }}
        >
          <Box component="span" sx={{ display: "flex", flexShrink: 0 }}>
            <Clock3 size={15} aria-hidden />
          </Box>
          <Typography
            component="time"
            dateTime={item.due}
            sx={{
              fontSize: ".8125rem",
              lineHeight: 1.35,
              fontWeight: overdue ? 700 : 500,
            }}
          >
            <Box
              component="span"
              sx={{ display: { xs: "inline", md: "none" } }}
            >
              {t("Due ")}
            </Box>
            {formatDueDate(item.due)}
          </Typography>
        </Box>
      ) : (
        <Typography
          sx={{
            color: "#53685C",
            fontSize: ".8125rem",
            display: { xs: "none", md: "block" },
          }}
        >
          —
        </Typography>
      )}
      <Button
        component={NextLink}
        href={item.href}
        endIcon={<ArrowRight size={15} />}
        aria-label={t("Open {value1}", { value1: String(item.title) })}
        sx={{
          gridColumn: { xs: 2, md: "auto" },
          justifySelf: "end",
          minHeight: 36,
          px: 1.25,
          borderRadius: 1.25,
          bgcolor: "#EFF5EC",
          color: "#234A37",
          "&:hover": { bgcolor: "#DFEDE1" },
        }}
      >
        {t("Open")}
      </Button>
    </Box>
  );
}

export default function AttentionPage() {
  const { t } = useLanguage();
  const [items, setItems] = useState<QueueItem[]>([]);
  const [filter, setFilter] = useState("All");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const load = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    setError("");
    const results = await Promise.allSettled([
      apiFetch("/invoices/"),
      apiFetch("/approvals/pending"),
      apiFetch("/exceptions"),
      apiFetch("/fleet/follow-ups"),
      apiFetch("/fleet/driver-salaries"),
    ]);
    try {
      if (
        results.every(
          (result) => result.status === "rejected" || !result.value.ok,
        )
      )
        throw new Error("All attention sources are unavailable.");
      if (
        results.some(
          (result) => result.status === "rejected" || !result.value.ok,
        )
      )
        setError(
          "Some sources could not load, so this queue may be incomplete.",
        );
      const payloads = await Promise.all(
        results.map(async (result) => {
          if (result.status === "rejected") return [];
          if (!result.value.ok) return [];
          return rows(await result.value.json());
        }),
      );
      const [invoices, approvals, exceptions, followUps, salaries] = payloads;
      const next: QueueItem[] = [];
      const localNow = new Date();
      localNow.setMinutes(localNow.getMinutes() - localNow.getTimezoneOffset());
      const localDate = localNow.toISOString().slice(0, 10);
      for (const invoice of invoices) {
        const id = display(invoice.id);
        if (!id) continue;
        const number = display(invoice.invoice_number) || id.slice(0, 8);
        const vendor =
          display(invoice.vendor_name || invoice.supplier_name) ||
          "Supplier to review";
        const status = display(invoice.status);
        const base = {
          id,
          title: `${vendor} · ${number}`,
          detail: `Invoice ${status.replaceAll("_", " ").toLowerCase()}`,
          href: "/invoices",
          due: display(invoice.due_date) || null,
        };
        const automation =
          invoice.automation && typeof invoice.automation === "object"
            ? (invoice.automation as { status?: string; message?: string })
            : {};
        if (["QUEUED", "RUNNING", "RETRY"].includes(automation.status || ""))
          continue;
        if (
          ["NEEDS_ATTENTION", "FAILED"].includes(automation.status || "") &&
          !["PAYMENT_READY", "EXPORTED", "APPROVAL_PENDING"].includes(status)
        )
          next.push({
            ...base,
            category: "Invoice review",
            detail:
              automation.message || "Automatic processing needs a decision.",
            priority: 1,
          });
        else if (
          ["UPLOADED", "EXTRACTING", "EXTRACTION_FAILED"].includes(status)
        )
          next.push({
            ...base,
            category:
              status === "EXTRACTION_FAILED"
                ? "Failed extraction"
                : "Invoice processing",
            detail:
              status === "EXTRACTION_FAILED"
                ? "Extraction failed. Retry or review the fields."
                : status === "EXTRACTING"
                  ? "Invoice is being extracted."
                  : "Invoice is waiting for extraction.",
            href: "/invoices",
            priority: status === "EXTRACTION_FAILED" ? 1 : 3,
          });
        else if (["REVIEW_REQUIRED", "EXCEPTION"].includes(status))
          next.push({
            ...base,
            category:
              status === "EXCEPTION" ? "Invoice exception" : "Invoice review",
            detail:
              status === "EXCEPTION"
                ? "Resolve invoice issues before matching or approval."
                : "Check the extracted fields and line items.",
            priority: status === "EXCEPTION" ? 1 : 2,
          });
        const dueDate = display(invoice.due_date);
        if (
          dueDate &&
          dueDate < localDate &&
          display(invoice.payment_status) !== "PAID" &&
          display(invoice.payment_status) !== "CANCELLED"
        )
          next.push({
            ...base,
            id: `${id}-payment`,
            category: "Overdue payment",
            detail: "Payment is past its due date.",
            href: "/payments",
            due: dueDate,
            priority: 1,
          });
      }
      for (const invoice of approvals) {
        const id = display(invoice.id);
        if (id)
          next.push({
            id: `approval-${id}`,
            category: "Pending approval",
            title: `${display(invoice.vendor_name || invoice.supplier_name) || "Invoice"} · ${display(invoice.invoice_number) || id.slice(0, 8)}`,
            detail: "This invoice is waiting for your approval.",
            href: "/approvals",
            priority: 2,
          });
      }
      for (const exception of exceptions) {
        const id = display(exception.id);
        if (id)
          next.push({
            id: `exception-${id}`,
            category: "Invoice exception",
            title: `${display(exception.invoice_number) || "Invoice"} · ${display(exception.code).replaceAll("_", " ")}`,
            detail: `Severity: ${display(exception.severity)}. Review the supporting evidence.`,
            href: "/exceptions",
            priority: 1,
          });
      }
      for (const followUp of followUps) {
        if (!["OPEN", "IN_PROGRESS"].includes(display(followUp.status)))
          continue;
        const id = display(followUp.id);
        if (id)
          next.push({
            id: `fleet-${id}`,
            category: "Fleet follow-up",
            title: display(followUp.description) || "Fleet follow-up",
            detail: display(followUp.status).replaceAll("_", " "),
            href: "/fleet/follow-ups",
            due: display(followUp.due_at) || null,
            priority: 1,
          });
      }
      for (const salary of salaries) {
        const remaining = Number(salary.remaining_amount || 0);
        if (remaining <= 0) continue;
        const id = display(salary.id);
        if (id)
          next.push({
            id: `salary-${id}`,
            category: "Driver salary balance",
            title: `${display((salary.driver as RecordRow | undefined)?.name) || "Driver"} · ${display(salary.period_start).slice(0, 7)}`,
            detail: `₹${remaining.toLocaleString("en-IN", { minimumFractionDigits: 2 })} remains to be paid.`,
            href: "/fleet/driver-salaries",
            priority: 2,
          });
      }
      next.sort(
        (a, b) =>
          a.priority - b.priority ||
          (a.due || "9999").localeCompare(b.due || "9999"),
      );
      if (
        silent &&
        results.some(
          (result) => result.status === "rejected" || !result.value.ok,
        )
      )
        throw new Error("Some attention sources could not refresh.");
      setItems(next);
    } catch (error) {
      if (silent) throw error;
      setError("Could not load the attention queue. Refresh to try again.");
    } finally {
      if (!silent) setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  const categoryCounts = useMemo(() => {
    const counts = new Map<string, number>([["All", items.length]]);
    for (const item of items)
      counts.set(item.category, (counts.get(item.category) ?? 0) + 1);
    return counts;
  }, [items]);
  const categories = [...categoryCounts.keys()];
  if (!categoryCounts.has(filter)) categories.push(filter);
  const visible =
    filter === "All" ? items : items.filter((item) => item.category === filter);
  const pagination = useListPagination(
    visible,
    filter,
    "Attention queue pagination",
  );
  const showSkeleton = loading && items.length === 0;
  const countsAvailable = !showSkeleton && (!error || items.length > 0);
  const highPriorityCount = items.filter((item) => item.priority === 1).length;

  return (
    <Box
      component="main"
      sx={{
        minWidth: 0,
        minHeight: "calc(100dvh - var(--workspace-navbar-height, 0px))",
        bgcolor: "#FAF9F5",
        color: "#20372B",
        px: { xs: 1.5, sm: 2.5, lg: 3 },
        py: { xs: 1.5, sm: 2.5 },
        display: "grid",
        alignContent: "start",
        gap: { xs: 1.5, sm: 2 },
      }}
    >
      <Box
        component="header"
        sx={{
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          gap: 0.5,
          borderRadius: 2.5,
          background:
            "radial-gradient(ellipse at 92% 0%, #356147, transparent 61%), linear-gradient(110deg, #193B2B, #234A37)",
          color: "#FFFFFF",
          px: { xs: 2, sm: 3 },
          py: { xs: 2, sm: 2.5 },
          minHeight: { sm: 110 },
        }}
      >
        <Typography
          component="h1"
          sx={{
            fontSize: { xs: "1.5rem", sm: "2rem" },
            fontWeight: 750,
            letterSpacing: "-.035em",
            lineHeight: 1.15,
          }}
        >
          {t("Needs attention")}
        </Typography>
        <Typography sx={{ fontSize: ".875rem", color: "#D7E9DC" }}>
          {t(
            "Review invoice issues, approvals, payments, and fleet follow-ups.",
          )}
        </Typography>
      </Box>

      <Box
        component="section"
        aria-label={t("Queue summary")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
        }}
      >
        <QueueMetric
          label={t("Queue items")}
          count={countsAvailable ? items.length : null}
          icon={ClipboardList}
        />
        <QueueMetric
          label={t("High priority")}
          count={countsAvailable ? highPriorityCount : null}
          icon={AlertCircle}
          alert={highPriorityCount > 0}
        />
        <QueueMetric
          label={t("Overdue payments")}
          count={
            countsAvailable
              ? (categoryCounts.get("Overdue payment") ?? 0)
              : null
          }
          icon={Wallet}
        />
      </Box>

      {error && (
        <Alert
          severity="warning"
          action={
            <Button
              color="inherit"
              onClick={() => void load()}
              disabled={loading}
              startIcon={<RefreshCw size={14} aria-hidden />}
            >
              {t("Retry")}
            </Button>
          }
        >
          <ProviderMessage message={error} />
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="attention-queue-heading"
        aria-busy={loading}
        sx={{
          minWidth: 0,
          overflow: "hidden",
          bgcolor: "background.paper",
          border: "1px solid",
          borderColor: "divider",
          borderRadius: 2,
          boxShadow: "0 2px 6px #20372B08",
        }}
      >
        <Box sx={{ px: { xs: 1.5, sm: 2 }, pt: 1.5, pb: 1.25 }}>
          <Box
            sx={{
              display: "flex",
              flexDirection: { xs: "column", sm: "row" },
              justifyContent: "space-between",
              alignItems: { xs: "stretch", sm: "center" },
              gap: { xs: 0, sm: 2 },
              "& > div": { mt: 0 },
            }}
          >
            <Typography
              component="h2"
              id="attention-queue-heading"
              sx={{
                fontSize: "1.0625rem",
                fontWeight: 700,
                letterSpacing: "-.015em",
              }}
            >
              {t("Work queue")}
            </Typography>
            <LiveData
              compact
              onRefresh={() => load(true)}
              paused={loading}
              interval={30000}
            />
          </Box>
          {!showSkeleton && (categories.length > 1 || filter !== "All") && (
            <Box
              role="group"
              aria-label={t("Filter queue by category")}
              sx={{ display: "flex", flexWrap: "wrap", gap: 0.75, mt: 1.25 }}
            >
              {categories.map((category) => {
                const selected = filter === category;
                return (
                  <Button
                    key={category}
                    onClick={() => setFilter(category)}
                    aria-pressed={selected}
                    sx={{
                      gap: 0.75,
                      minHeight: 34,
                      px: 1.25,
                      borderRadius: 1.25,
                      border: "1px solid",
                      borderColor: selected ? "#C7DFCD" : "#E2E8DF",
                      bgcolor: selected ? "#E2F0E5" : "#FFFFFF",
                      color: selected ? "#174C35" : "#53685C",
                      "&:hover": { bgcolor: "#F0F5ED" },
                    }}
                  >
                    {category}
                    <Box
                      component="span"
                      sx={{
                        px: 0.625,
                        borderRadius: 1,
                        bgcolor: selected ? "#CEE6D4" : "#F0F3EC",
                        fontSize: ".75rem",
                        fontVariantNumeric: "tabular-nums",
                      }}
                    >
                      {countFormat.format(categoryCounts.get(category) ?? 0)}
                    </Box>
                  </Button>
                );
              })}
            </Box>
          )}
        </Box>

        {showSkeleton ? (
          <ContentSkeleton
            variant="table"
            rows={4}
            label={t("Loading attention items")}
          />
        ) : visible.length ? (
          <>
            <Box
              sx={{
                ...rowLayout,
                display: { xs: "none", md: "grid" },
                borderTop: "1px solid",
                borderColor: "divider",
                py: 0.75,
                bgcolor: "#F6F8F2",
                color: "#53685C",
                fontSize: ".75rem",
                fontWeight: 700,
              }}
            >
              <span>{t("Item")}</span>
              <span>{t("Due")}</span>
              <Box component="span" sx={{ textAlign: "right", pr: 1.25 }}>
                {t("Action")}
              </Box>
            </Box>
            <Box component="ul" sx={{ listStyle: "none", p: 0, m: 0 }}>
              {pagination.rows.map((item) => (
                <QueueRow key={item.id} item={item} />
              ))}
            </Box>
            {pagination.controls}
          </>
        ) : (
          <Box
            sx={{
              textAlign: "center",
              px: 2,
              py: { xs: 3, sm: 4 },
              borderTop: "1px solid",
              borderColor: "divider",
            }}
          >
            <Box
              sx={{
                mx: "auto",
                display: "grid",
                placeItems: "center",
                width: 44,
                height: 44,
                borderRadius: 1.5,
                bgcolor: error ? "#F8ECD9" : "#E8F1E8",
                color: error ? "#794310" : "#234A37",
              }}
            >
              {error ? (
                <AlertCircle size={22} aria-hidden />
              ) : (
                <CheckCircle2 size={22} aria-hidden />
              )}
            </Box>
            <Typography
              component="h3"
              sx={{ mt: 1, fontSize: "1rem", fontWeight: 700 }}
            >
              {error
                ? t("No items to show from the loaded sources")
                : filter === "All"
                  ? t("You’re all caught up")
                  : t("No items in this category")}
            </Typography>
            {filter !== "All" && (
              <Button onClick={() => setFilter("All")} sx={{ mt: 0.5 }}>
                {t("Show all items")}
              </Button>
            )}
            {!error && filter === "All" && (
              <Typography
                sx={{ mt: 0.5, fontSize: ".8125rem", color: "#53685C" }}
              >
                {t("New work will appear here when it needs action.")}
              </Typography>
            )}
          </Box>
        )}
      </Box>
    </Box>
  );
}
