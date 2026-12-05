"use client";
import { useLanguage, translateLabel } from "@/components/language-provider";

import NextLink from "next/link";
import { useTheme } from "@mui/material/styles";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Box from "@mui/material/Box";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";

import Link from "@mui/material/Link";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableHead from "@mui/material/TableHead";
import TableRow from "@mui/material/TableRow";
import { LineChart } from "@mui/x-charts/LineChart";
import { BarChart } from "@mui/x-charts/BarChart";

import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import { useId, useState } from "react";
import { ArrowRight } from "lucide-react";

import type { ReactNode } from "react";
import { decimalAmount, formatMoney, minorUnits } from "@/lib/finance";

export type DashboardAnalytics = {
  days: number;
  start_date: string;
  end_date: string;
  as_of: string;
  daily_uploads: { date: string; count: number }[];
  previous_uploads: number;
  payable_aging?: { bucket: string; amount: string; count: number }[];
};
const title = (value: string) =>
  value
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
const number = (value: number) => new Intl.NumberFormat("en-IN").format(value);
const date = (value: string) =>
  new Date(`${value}T12:00:00`).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
  });
const issueLabels: Record<string, string> = {
  MANUAL_REVIEW: "Manual review needed",
  VENDOR_NOT_APPROVED: "Supplier needs approval",
  QTY_OVER_INVOICE: "Quantity mismatch",
  MISSING_GRN: "Goods receipt missing",
};
const agingLabels: Record<string, string> = {
  NOT_OVERDUE: "Not overdue",
  DAYS_1_7: "1–7 days overdue",
  DAYS_8_30: "8–30 days overdue",
  DAYS_31_PLUS: "31+ days overdue",
  NO_DUE_DATE: "Due date missing",
};

function ChartCard({
  title,
  subtitle,
  metric,
  detail,
  href,
  children,
  data,
  control,
}: {
  title: string;
  subtitle?: string;
  metric?: ReactNode;
  detail?: string;
  href?: string;
  control?: ReactNode;
  children: ReactNode;
  data: { label: string; value: string }[];
}) {
  const { t } = useLanguage();
  const [open, setOpen] = useState(false);
  const titleId = useId();
  return (
    <Card
      component="section"
      variant="outlined"
      sx={{
        minWidth: 0,
        borderRadius: 3,
        bgcolor: "background.paper",
        borderColor: "divider",
        boxShadow: "0 2px 8px #20372B08",
        transition: "box-shadow 0.2s ease, border-color 0.2s ease",
        "&:hover": { boxShadow: "0 4px 16px #20372B0A" },
      }}
    >
      <CardContent
        sx={{
          p: { xs: 2, sm: 2.5 },
          height: "100%",
          display: "flex",
          flexDirection: "column",
          "&:last-child": { pb: { xs: 2, sm: 2.5 } },
        }}
      >
        <Stack
          direction="row"
          useFlexGap
          sx={{
            justifyContent: "space-between",
            alignItems: "flex-start",
            flexWrap: "wrap",
            gap: 1,
          }}
        >
          <Box>
            <Typography
              component="h2"
              sx={{
                fontFamily: "var(--font-display)",
                fontWeight: 700,
                fontSize: "1.0625rem",
                letterSpacing: "-.015em",
              }}
            >
              {title}
            </Typography>
            {subtitle && (
              <Typography
                variant="caption"
                color="text.secondary"
                sx={{
                  display: "block",
                  mt: 0.25,
                  fontFamily: "var(--font-sans)",
                }}
              >
                {translateLabel(subtitle, t)}
              </Typography>
            )}
          </Box>
          {control}
        </Stack>
        {metric != null && (
          <Typography
            component="div"
            sx={{
              mt: 1.5,
              fontFamily: "var(--font-display)",
              fontSize: "1.875rem",
              lineHeight: 1.05,
              fontWeight: 700,
              fontVariantNumeric: "tabular-nums",
              letterSpacing: "-.02em",
              overflowWrap: "anywhere",
            }}
          >
            {metric}
          </Typography>
        )}
        {detail && (
          <Typography
            variant="caption"
            color="text.secondary"
            sx={{ mt: 0.5, fontFamily: "var(--font-sans)" }}
          >
            {detail}
          </Typography>
        )}
        <Box sx={{ flex: 1, minWidth: 0, py: 1.5 }}>{children}</Box>
        {(data.length > 0 || href) && (
          <Stack
            direction="row"
            useFlexGap
            sx={{
              flexWrap: "wrap",
              gap: 0.5,
              justifyContent: "space-between",
              alignItems: "center",
              borderTop: "1px solid",
              borderColor: "divider",
              pt: 1,
              mt: "auto",
            }}
          >
            {data.length > 0 && (
              <Button
                size="small"
                aria-label={t("View {value1} data", {
                  value1: String(title.toLowerCase()),
                })}
                onClick={() => setOpen(true)}
                sx={{
                  fontFamily: "var(--font-industrial)",
                  textTransform: "none",
                  fontWeight: 500,
                }}
              >
                {t("View data")}
              </Button>
            )}
            {href && (
              <Link
                component={NextLink}
                href={href}
                variant="body2"
                aria-label={t("Open workspace for {value1}", {
                  value1: String(title.toLowerCase()),
                })}
                sx={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 0.5,
                  ml: "auto",
                  py: 0.75,
                  fontWeight: 600,
                  fontFamily: "var(--font-industrial)",
                  textTransform: "none",
                }}
              >
                {href === "/payments"
                  ? t("Go to payments")
                  : href === "/exceptions"
                    ? t("Go to exceptions")
                    : t("Go to invoices")}{" "}
                <ArrowRight size={14} aria-hidden />
              </Link>
            )}
          </Stack>
        )}
        <Dialog
          open={open}
          onClose={() => setOpen(false)}
          fullWidth
          maxWidth="sm"
          aria-labelledby={titleId}
        >
          <DialogTitle id={titleId} sx={{ fontFamily: "var(--font-display)" }}>
            {title}
          </DialogTitle>
          <DialogContent dividers>
            <Table
              size="small"
              aria-label={t("{value1} data", { value1: String(title) })}
            >
              <TableHead>
                <TableRow>
                  <TableCell
                    sx={{
                      fontFamily: "var(--font-industrial)",
                      fontWeight: 600,
                      textTransform: "uppercase",
                      letterSpacing: "0.06em",
                      fontSize: "0.6875rem",
                    }}
                  >
                    {t("Category / date")}
                  </TableCell>
                  <TableCell
                    align="right"
                    sx={{
                      fontFamily: "var(--font-industrial)",
                      fontWeight: 600,
                      textTransform: "uppercase",
                      letterSpacing: "0.06em",
                      fontSize: "0.6875rem",
                    }}
                  >
                    {t("Value")}
                  </TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {data.map((row) => (
                  <TableRow key={row.label}>
                    <TableCell sx={{ fontFamily: "var(--font-sans)" }}>
                      {row.label}
                    </TableCell>
                    <TableCell
                      align="right"
                      sx={{
                        fontFamily: "var(--font-mono)",
                        fontVariantNumeric: "tabular-nums",
                      }}
                    >
                      {row.value}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </DialogContent>
          <DialogActions>
            <Button
              onClick={() => setOpen(false)}
              sx={{
                fontFamily: "var(--font-industrial)",
                textTransform: "none",
              }}
            >
              {t("Close")}
            </Button>
          </DialogActions>
        </Dialog>
      </CardContent>
    </Card>
  );
}

function StatItem({
  label,
  value,
  color,
}: {
  label: string;
  value: string | number;
  color: string;
}) {
  return (
    <Box sx={{ display: "flex", alignItems: "center", gap: 0.75, py: 0.5 }}>
      <Box
        sx={{
          width: 8,
          height: 8,
          borderRadius: "50%",
          bgcolor: color,
          flexShrink: 0,
        }}
      />
      <Typography
        variant="caption"
        color="text.secondary"
        sx={{ flex: 1, fontFamily: "var(--font-sans)" }}
      >
        {label}
      </Typography>
      <Typography
        variant="caption"
        sx={{
          fontWeight: 700,
          fontVariantNumeric: "tabular-nums",
          fontFamily: "var(--font-mono)",
        }}
      >
        {value}
      </Typography>
    </Box>
  );
}

export function OverviewCharts({
  byStatus,
  exceptions,
  analytics,
  allowedPaths,
  statusCards,
  uploadRange,
}: {
  byStatus: Record<string, number>;
  exceptions: { code: string; count: number }[];
  analytics?: DashboardAnalytics;
  allowedPaths?: string[];
  statusCards: ReactNode;
  uploadRange: ReactNode;
}) {
  const { t } = useLanguage();
  const theme = useTheme();
  const tickLabelStyle = { fontSize: 11, fontFamily: "var(--font-mono)" };
  const primary = theme.palette.primary.main;
  const link = (path: string) =>
    !allowedPaths || allowedPaths.includes(path) ? path : undefined;
  const stages = [
    {
      label: "Processing",
      statuses: ["UPLOADED", "EXTRACTING"],
      color: "#607D57",
    },
    { label: "Needs review", statuses: ["REVIEW_REQUIRED"], color: "#d28b20" },
    {
      label: "Blocked",
      statuses: ["EXTRACTION_FAILED", "EXCEPTION"],
      color: "#c24145",
    },
    {
      label: "Match or approve",
      statuses: ["MATCHED", "APPROVAL_PENDING", "APPROVED"],
      color: "#786B45",
    },
    { label: "Ready to pay", statuses: ["PAYMENT_READY"], color: primary },
    { label: "Exported", statuses: ["EXPORTED"], color: "#607D57" },
    { label: "Rejected", statuses: ["REJECTED"], color: "#64705F" },
  ].map((stage) => ({
    ...stage,
    count: stage.statuses.reduce(
      (sum, status) => sum + (byStatus[status] || 0),
      0,
    ),
  }));
  const total = Object.values(byStatus).reduce((sum, count) => sum + count, 0);
  const statusSegments = stages.filter((stage) => stage.count > 0);
  const statusTotal = statusSegments.reduce(
    (sum, stage) => sum + stage.count,
    0,
  );
  let statusOffset = 0;
  const statusGradient = statusSegments
    .map((stage) => {
      const start = statusOffset;
      statusOffset += stage.count;
      return `${stage.color} ${(start / statusTotal) * 100}% ${(statusOffset / statusTotal) * 100}%`;
    })
    .join(", ");
  const issues = exceptions
    .filter((item) => item.count > 0)
    .sort((a, b) => b.count - a.count);
  const issueTotal = issues.reduce((sum, item) => sum + item.count, 0);
  const uploads = analytics?.daily_uploads || [];
  const uploadTotal = uploads.reduce((sum, item) => sum + item.count, 0);
  const previous = analytics?.previous_uploads || 0;
  const change =
    previous > 0
      ? `${uploadTotal >= previous ? "+" : ""}${Math.round(((uploadTotal - previous) / previous) * 100)}% vs previous ${analytics?.days} days`
      : undefined;
  const aging = analytics?.payable_aging;
  const outstanding =
    aging?.reduce((sum, item) => sum + minorUnits(item.amount), 0n) ?? 0n;
  const overdue =
    aging
      ?.filter((item) => !["NOT_OVERDUE", "NO_DUE_DATE"].includes(item.bucket))
      .reduce((sum, item) => sum + minorUnits(item.amount), 0n) ?? 0n;
  return (
    <>
      <Box
        sx={{
          display: "grid",
          gap: 1.5,
          gridTemplateColumns: "minmax(0, 1fr)",
          "@container workspace-overview (min-width: 760px)": {
            gridTemplateColumns: "minmax(0, 1.85fr) minmax(280px, 1fr)",
          },
        }}
      >
        <ChartCard
          title={t("Invoices received")}
          control={uploadRange}
          subtitle={
            analytics
              ? t("{value1} – {value2} · {value3} calendar days", {
                  value1: String(date(analytics.start_date)),
                  value2: String(date(analytics.end_date)),
                  value3: String(analytics.days),
                })
              : t("Upload history")
          }
          metric={analytics ? number(uploadTotal) : undefined}
          detail={change}
          href={link("/invoices")}
          data={uploads.map((item) => ({
            label: item.date,
            value: number(item.count),
          }))}
        >
          {analytics && uploadTotal > 0 ? (
            <Box
              sx={{ height: "clamp(180px, 28dvh, 300px)", minWidth: 0 }}
              role="img"
              aria-label={t(
                "{value1} invoices uploaded over {value2} days. The data table lists exact daily counts.",
                { value1: String(uploadTotal), value2: String(analytics.days) },
              )}
            >
              <LineChart
                xAxis={[
                  {
                    scaleType: "point",
                    tickLabelStyle,
                    height: 28,
                    data: uploads.map((item) => item.date),
                    valueFormatter: date,
                    tickInterval: uploads
                      .filter(
                        (_, index) =>
                          index % Math.ceil(uploads.length / 5) === 0,
                      )
                      .map((item) => item.date),
                  },
                ]}
                yAxis={[{ min: 0, tickMinStep: 1, tickLabelStyle, width: 38 }]}
                series={[
                  {
                    data: uploads.map((item) => item.count),
                    label: "Invoices uploaded",
                    color: primary,
                    showMark: false,
                    curve: "linear",
                    area: true,
                    valueFormatter: (value) => number(value ?? 0),
                  },
                ]}
                grid={{ horizontal: true }}
                hideLegend
                skipAnimation
                margin={{ left: 4, right: 16, top: 8, bottom: 2 }}
                sx={{
                  "& .MuiAreaElement-root": { fillOpacity: 0.12 },
                  "& .MuiLineElement-root": { strokeWidth: 2.5 },
                }}
              />
            </Box>
          ) : (
            <Box
              sx={{
                minHeight: 120,
                display: "grid",
                placeItems: "center",
                textAlign: "center",
                bgcolor: "#F6F8F2",
                borderRadius: 2,
                px: 2,
              }}
            >
              <Typography
                variant="body2"
                color="text.secondary"
                sx={{ fontFamily: "var(--font-sans)" }}
              >
                {analytics
                  ? t("No uploads in this period.")
                  : t("Upload history is unavailable.")}
              </Typography>
            </Box>
          )}
        </ChartCard>
        <Box
          sx={{ minWidth: 0, display: "grid", gap: 1.5, alignContent: "start" }}
        >
          {statusCards}
        </Box>
      </Box>
      <Box
        sx={{
          display: "grid",
          gap: 1.5,
          gridTemplateColumns: "minmax(0, 1fr)",
          "@container workspace-overview (min-width: 610px)": {
            gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
          },
        }}
      >
        <ChartCard
          title={t("Invoices by status")}
          href={link("/invoices")}
          data={stages.map((stage) => ({
            label: stage.label,
            value: number(stage.count),
          }))}
        >
          {total > 0 && statusSegments.length > 0 ? (
            <Box
              sx={{
                display: "flex",
                flexWrap: "wrap",
                alignItems: "center",
                justifyContent: "center",
                gap: { xs: 2, lg: 3 },
                py: 1.5,
                flex: 1,
                width: "100%",
                maxWidth: 460,
                mx: "auto",
              }}
            >
              <Box
                sx={{
                  width: { xs: 110, xl: 150 },
                  aspectRatio: "1",
                  flexShrink: 0,
                  borderRadius: "50%",
                  display: "grid",
                  placeItems: "center",
                  background: `conic-gradient(${statusGradient})`,
                }}
              >
                <Box
                  sx={{
                    width: "72%",
                    aspectRatio: "1",
                    borderRadius: "50%",
                    bgcolor: "background.paper",
                    display: "grid",
                    placeContent: "center",
                    textAlign: "center",
                  }}
                >
                  <Typography
                    sx={{
                      fontFamily: "var(--font-display)",
                      fontSize: { xs: 24, xl: 28 },
                      fontWeight: 800,
                      lineHeight: 1.1,
                    }}
                  >
                    {number(total)}
                  </Typography>
                  <Typography
                    variant="caption"
                    color="text.secondary"
                    sx={{ fontFamily: "var(--font-sans)" }}
                  >
                    {t("Invoices")}
                  </Typography>
                </Box>
              </Box>
              <Box
                component="ul"
                sx={{
                  flex: "1 1 140px",
                  listStyle: "none",
                  m: 0,
                  p: 0,
                  display: "flex",
                  flexDirection: "column",
                  gap: 0.5,
                }}
              >
                {statusSegments.map((stage) => (
                  <Box
                    component="li"
                    key={stage.label}
                    sx={{
                      display: "flex",
                      alignItems: "center",
                      gap: 0.75,
                      py: 0.5,
                    }}
                  >
                    <Box
                      aria-hidden="true"
                      sx={{
                        width: 10,
                        height: 10,
                        flexShrink: 0,
                        borderRadius: "50%",
                        bgcolor: stage.color,
                      }}
                    />
                    <Typography
                      variant="caption"
                      color="text.secondary"
                      sx={{ flex: 1, fontFamily: "var(--font-sans)" }}
                    >
                      {stage.label}
                    </Typography>
                    <Typography
                      variant="caption"
                      sx={{
                        fontWeight: 700,
                        fontVariantNumeric: "tabular-nums",
                        fontFamily: "var(--font-mono)",
                      }}
                    >
                      {number(stage.count)}
                    </Typography>
                  </Box>
                ))}
              </Box>
            </Box>
          ) : (
            <Typography
              variant="body2"
              color="text.secondary"
              sx={{
                textAlign: "center",
                py: 2,
                fontFamily: "var(--font-sans)",
              }}
            >
              {total
                ? t("No status breakdown available.")
                : t("No invoices yet.")}
            </Typography>
          )}
        </ChartCard>
        <ChartCard
          title={t("Top invoice issues")}
          metric={`${number(issueTotal)} open`}
          href={link("/exceptions")}
          data={issues.map((item) => ({
            label: issueLabels[item.code] ?? title(item.code),
            value: number(item.count),
          }))}
        >
          {issueTotal > 0 ? (
            <Box component="ul" sx={{ listStyle: "none", m: 0, p: 0, mt: 0.5 }}>
              {issues.slice(0, 4).map((item) => (
                <Box
                  component="li"
                  key={item.code}
                  sx={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 1,
                    py: 0.75,
                    borderBottom: "1px solid",
                    borderColor: "divider",
                  }}
                >
                  <Typography
                    variant="body2"
                    sx={{ fontFamily: "var(--font-sans)" }}
                  >
                    {issueLabels[item.code] ?? title(item.code)}
                  </Typography>
                  <Typography
                    variant="body2"
                    sx={{
                      fontWeight: 700,
                      fontVariantNumeric: "tabular-nums",
                      fontFamily: "var(--font-mono)",
                    }}
                  >
                    {item.count}
                  </Typography>
                </Box>
              ))}
              {issues.length > 4 && (
                <Typography
                  component="li"
                  variant="caption"
                  color="text.secondary"
                  sx={{ mt: 0.75, fontFamily: "var(--font-sans)" }}
                >
                  {t("More issue types in View data")}
                </Typography>
              )}
            </Box>
          ) : (
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                py: 2,
              }}
            >
              <Typography
                variant="body2"
                color="text.secondary"
                sx={{ fontFamily: "var(--font-sans)" }}
              >
                {t("No open invoice issues.")}
              </Typography>
            </Box>
          )}
        </ChartCard>
        {aging && (
          <ChartCard
            title={t("Supplier balances")}
            metric={formatMoney(decimalAmount(outstanding))}
            detail={`${formatMoney(decimalAmount(overdue))} overdue`}
            href={link("/payments")}
            data={aging.map((item) => ({
              label: agingLabels[item.bucket] || item.bucket,
              value: `${formatMoney(item.amount)} · ${item.count} invoices`,
            }))}
          >
            {outstanding > 0n ? (
              <Box
                component="ul"
                sx={{
                  listStyle: "none",
                  m: 0,
                  py: 1,
                  px: 0,
                  display: "grid",
                  gap: 1,
                }}
              >
                {aging
                  .filter((item) => minorUnits(item.amount) > 0n)
                  .map((item) => (
                    <Box component="li" key={item.bucket}>
                      <Box
                        sx={{
                          display: "flex",
                          justifyContent: "space-between",
                          flexWrap: "wrap",
                          gap: 0.5,
                          mb: 0.5,
                        }}
                      >
                        <Typography
                          variant="caption"
                          color="text.secondary"
                          sx={{ fontFamily: "var(--font-sans)" }}
                        >
                          {agingLabels[item.bucket] || item.bucket}
                        </Typography>
                        <Typography
                          variant="caption"
                          sx={{
                            fontWeight: 700,
                            fontVariantNumeric: "tabular-nums",
                            fontFamily: "var(--font-mono)",
                          }}
                        >
                          {formatMoney(item.amount)}
                        </Typography>
                      </Box>
                      <Box
                        aria-hidden
                        sx={{
                          mt: 0.4,
                          height: 6,
                          borderRadius: 3,
                          bgcolor: "action.selected",
                        }}
                      >
                        <Box
                          sx={{
                            height: "100%",
                            borderRadius: 3,
                            bgcolor:
                              item.bucket === "NOT_OVERDUE"
                                ? "primary.main"
                                : "warning.main",
                            width:
                              (Number(minorUnits(item.amount)) /
                                Number(outstanding)) *
                                100 +
                              "%",
                          }}
                        />
                      </Box>
                    </Box>
                  ))}
              </Box>
            ) : (
              <Box
                sx={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  py: 2,
                }}
              >
                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{ fontFamily: "var(--font-sans)" }}
                >
                  {t("No outstanding balances.")}
                </Typography>
              </Box>
            )}
          </ChartCard>
        )}
      </Box>
    </>
  );
}
