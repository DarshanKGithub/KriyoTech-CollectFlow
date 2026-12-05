"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { ArrowRight, ClipboardCheck, RefreshCw, Search } from "lucide-react";
import { apiFetch } from "@/lib/api";
import {
  Alert,
  Box,
  Button,
  Chip,
  InputAdornment,
  TextField,
  Typography,
} from "@mui/material";
import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";
import { UiSelect } from "@/components/product-ui";
import { TripPodVerificationDialog } from "@/components/trip-pod-verification-dialog";

type State = "MISSING" | "REVIEW" | "INVOICED";
type Shipment = {
  id: string;
  order_number: string;
  customer: string;
  state: State;
  blockers: string[];
  amount: string | null;
  invoice_number: string | null;
  invoice_status: string | null;
  needs_rate: boolean;
};
type Trip = {
  id: string;
  trip_number: string;
  origin: string;
  destination: string;
  delivered_at: string;
  state: State;
  blockers: string[];
  shipments: Shipment[];
  approved_cost: string | null;
  estimated_margin: string | null;
  can_retry: boolean;
  needs_receiver: boolean;
  needs_exception_review: boolean;
  delivery_exception: { shortage: string; damage: string } | null;
  pod_info: {
    id: number;
    receiver_name: string;
    verification_status: "PENDING" | "APPROVED" | "REJECTED";
    verification_notes?: string;
    shortage_claim_amount?: string;
    damage_claim_amount?: string;
    has_claims?: boolean;
  } | null;
  cost_holds: { id: string; description: string }[];
};
type QueuePage = {
  count: number;
  next: string | null;
  previous: string | null;
  results: { trips: Trip[]; can_prepare: boolean };
};
type DraftResult = {
  order_number: string;
  invoice_number?: string;
  created: boolean;
  reason: string | null;
};
type Correction = {
  tripId: string;
  field: "receiver_name" | "agreed_amount" | "exception_review" | "followup_id";
  orderId?: string;
  followupId?: string;
};

const status = {
  MISSING: {
    label: "Missing information",
    bgcolor: "#F8ECD9",
    color: "#794310",
  },
  REVIEW: { label: "Ready for review", bgcolor: "#E9F0F4", color: "#31586A" },
  INVOICED: { label: "Invoiced", bgcolor: "#E2F0E5", color: "#174C35" },
};
const money = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
});
const currency = (amount: string | null) =>
  amount === null ? "—" : money.format(Number(amount));
const tripLink = (trip: Trip) =>
  "/fleet/trips?q=" + encodeURIComponent(trip.trip_number);

const number = new Intl.NumberFormat("en-IN");
const timestamp = new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium",
  timeStyle: "short",
});
const panel = {
  minWidth: 0,
  bgcolor: "#FFFFFF",
  border: "1px solid",
  borderColor: "divider",
  borderRadius: 2.5,
  boxShadow: "0 2px 6px #20372B08",
};
const muted = { color: "#53685C", fontSize: ".8125rem", lineHeight: 1.45 };
const iconTile = {
  width: 36,
  height: 36,
  display: "grid",
  placeItems: "center",
  flexShrink: 0,
  borderRadius: 2,
  bgcolor: "#E5EFE6",
  color: "#214735",
};
const wide = "@container billing-queue (min-width: 880px)";
const medium = "@container billing-queue (min-width: 560px)";
const shipmentGrid = {
  display: "grid",
  gap: 1,
  alignItems: "start",
  [medium]: {
    gridTemplateColumns:
      "minmax(0, 1fr) minmax(80px, .4fr) minmax(118px, .5fr)",
    alignItems: "center",
  },
};

function StateBadge({ state }: { state: State }) {
  const { label, bgcolor, color } = status[state];
  return (
    <Chip
      size="small"
      label={label}
      sx={{
        bgcolor,
        color,
        fontWeight: 700,
        height: "auto",
        minHeight: 24,
        maxWidth: "100%",
        "& .MuiChip-label": { whiteSpace: "normal", py: 0.35 },
      }}
    />
  );
}

function Blockers({ reasons }: { reasons: string[] }) {
  if (!reasons.length) return null;
  return (
    <Box
      component="ul"
      sx={{ listStyle: "disc", mt: 0.35, mb: 0, pl: 2.25, color: "#794310" }}
    >
      {reasons.map((reason, index) => (
        <Typography
          component="li"
          key={`${reason}-${index}`}
          sx={{ fontSize: ".8125rem" }}
        >
          {reason}
        </Typography>
      ))}
    </Box>
  );
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(path, { cache: "no-store", ...init });
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const message = body?.error?.message ?? body?.error ?? body?.detail;
    throw new Error(
      typeof message === "string"
        ? message
        : "Could not complete the billing request. Check the details and retry.",
    );
  }
  return body as T;
}

export function ReadyToBillQueue({ revision = 0 }: { revision?: number }) {
  const { t } = useLanguage();
  const [data, setData] = useState<QueuePage | null>(null);
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [reload, setReload] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{
    id: string;
    text: string;
    error: boolean;
  } | null>(null);
  const [correction, setCorrection] = useState<Correction | null>(null);
  const [verifyingPodTrip, setVerifyingPodTrip] = useState<Trip | null>(null);
  useEffect(() => {
    const fromLink = new URLSearchParams(window.location.search).get(
      "billing_search",
    );
    if (fromLink) {
      setQuery(fromLink);
      setSearch(fromLink);
    }
  }, []);
  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    const params = new URLSearchParams({ q: query, page: String(page) });
    request<QueuePage>(`/fleet/ready-to-bill?${params}`)
      .then((result) => {
        if (active) setData(result);
      })
      .catch((failure) => {
        if (active) setError(failure.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [query, page, reload, revision]);

  async function save(trip: Trip, fields?: Record<string, string | boolean>) {
    if (busy) return;
    setBusy(trip.id);
    setFeedback(null);
    try {
      const route = fields ? "correction" : "prepare";
      const result = await request<{ orders: DraftResult[]; warning?: string }>(
        `/fleet/ready-to-bill/${trip.id}/${route}`,
        {
          method: "POST",
          body: JSON.stringify(fields ?? {}),
        },
      );
      const created = result.orders.filter((order) => order.created).length;
      const holds = result.orders
        .filter((order) => order.reason)
        .map((order) => `${order.order_number} · ${order.reason}`);
      const summary = created
        ? `${created} invoice draft${created === 1 ? "" : "s"} prepared for review.`
        : fields
          ? "Correction saved."
          : "No new draft was created.";
      setFeedback({
        id: trip.id,
        text: result.warning || [summary, ...holds].join(" "),
        error: false,
      });
      setCorrection(null);
    } catch (failure) {
      setFeedback({
        id: trip.id,
        text:
          failure instanceof Error
            ? failure.message
            : "Could not update the trip.",
        error: true,
      });
    } finally {
      setBusy(null);
      setReload((value) => value + 1);
    }
  }

  function submitCorrection(
    event: FormEvent<HTMLFormElement>,
    trip: Trip,
    current: Correction,
  ) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const payload: Record<string, string | boolean> = {
      reason: String(values.get("reason") ?? "").trim(),
    };
    if (current.field === "followup_id" && current.followupId) {
      payload.followup_id = current.followupId;
      payload.followup_action = String(values.get("followup_action"));
    } else {
      payload[current.field] =
        current.field === "exception_review"
          ? true
          : String(values.get("value") ?? "").trim();
    }
    if (current.orderId) payload.order_id = current.orderId;
    void save(trip, payload);
  }

  const canPrepare = data?.results.can_prepare === true;
  const trips = data?.results.trips ?? [];

  return (
    <Box
      component="section"
      aria-labelledby="billing-queue-heading"
      aria-busy={loading}
      sx={{
        display: "grid",
        gap: 1.25,
        minWidth: 0,
        containerType: "inline-size",
        containerName: "billing-queue",
      }}
    >
      <Box
        component="header"
        sx={{
          ...panel,
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 1.25,
          p: { xs: 1.5, sm: 2 },
        }}
      >
        <Box>
          <Typography
            id="billing-queue-heading"
            component="h2"
            sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
          >
            {t("Trip billing queue")}
          </Typography>
          {!loading && !error && data && (
            <Typography aria-live="polite" sx={muted}>
              {number.format(data.count)}
              {t(" delivered ")}
              {data.count === 1 ? t("trip") : t("trips")}
              {query ? t(" matching search") : ""}
            </Typography>
          )}
        </Box>
        <Box
          component="form"
          role="search"
          aria-label={t("Find a delivery")}
          onSubmit={(event) => {
            event.preventDefault();
            setPage(1);
            setQuery(search.trim());
            setReload((value) => value + 1);
          }}
          sx={{
            flex: "1 1 340px",
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "flex-end",
            gap: 0.75,
          }}
        >
          <TextField
            size="small"
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder={t("Trip, order, or customer")}
            slotProps={{
              htmlInput: { "aria-label": "Find a delivery", maxLength: 100 },
              input: {
                startAdornment: (
                  <InputAdornment position="start">
                    <Search size={16} aria-hidden />
                  </InputAdornment>
                ),
              },
            }}
            sx={{
              flex: "1 1 185px",
              minWidth: 0,
              [wide]: { flex: "0 1 300px" },
            }}
          />
          <Button
            type="submit"
            variant="outlined"
            disabled={Boolean(busy)}
            sx={{ minHeight: 40 }}
          >
            {t("Search")}
          </Button>
          {query && (
            <Button
              size="small"
              disabled={Boolean(busy)}
              onClick={() => {
                setSearch("");
                setQuery("");
                setPage(1);
              }}
            >
              {t("Clear search")}
            </Button>
          )}
          <Button
            size="small"
            startIcon={<RefreshCw size={15} aria-hidden />}
            disabled={loading || Boolean(busy)}
            onClick={() => setReload((value) => value + 1)}
          >
            {t("Refresh")}
          </Button>
        </Box>
      </Box>

      {error && (
        <Alert
          severity="error"
          action={
            <Button
              color="inherit"
              size="small"
              onClick={() => setReload((value) => value + 1)}
            >
              {t("Retry")}
            </Button>
          }
        >
          <ProviderMessage message={error} />
        </Alert>
      )}
      {loading ? (
        <Box sx={panel}>
          <ContentSkeleton
            variant="table"
            rows={5}
            label={t("Checking delivered trips")}
          />
        </Box>
      ) : (
        !error &&
        (trips.length > 0 ? (
          trips.map((trip) => (
            <BillingTrip
              key={trip.id}
              trip={trip}
              canPrepare={canPrepare}
              busy={busy}
              correction={correction?.tripId === trip.id ? correction : null}
              feedback={feedback?.id === trip.id ? feedback : null}
              onCorrect={setCorrection}
              onVerifyPod={setVerifyingPodTrip}
              onSubmit={submitCorrection}
              onPrepare={() => void save(trip)}
            />
          ))
        ) : (
          <Box sx={panel}>
            <EmptyState
              kind={query ? "search" : "empty"}
              title={
                query
                  ? t("No delivered trips match your search")
                  : t("No trips ready for billing review")
              }
              description={
                query
                  ? t("Try another trip, order, or customer.")
                  : t("Delivered trips will appear here for billing review.")
              }
            />
          </Box>
        ))
      )}

      {!loading && !error && data && (page > 1 || data.next) && (
        <Box
          component="nav"
          aria-label={t("Billing queue pages")}
          sx={{
            ...panel,
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 1,
            px: 2,
            py: 1,
          }}
        >
          <Typography sx={muted}>
            {t("Page ")}
            {number.format(page)}
          </Typography>
          <Box sx={{ display: "flex", gap: 0.75 }}>
            <Button
              size="small"
              variant="outlined"
              disabled={!data.previous || Boolean(busy)}
              onClick={() => setPage((value) => value - 1)}
            >
              {t("Previous")}
            </Button>
            <Button
              size="small"
              variant="outlined"
              disabled={!data.next || Boolean(busy)}
              onClick={() => setPage((value) => value + 1)}
            >
              {t("Next")}
            </Button>
          </Box>
        </Box>
      )}

      {verifyingPodTrip && (
        <TripPodVerificationDialog
          tripId={verifyingPodTrip.id}
          tripNumber={verifyingPodTrip.trip_number}
          podInfo={verifyingPodTrip.pod_info}
          shortage={verifyingPodTrip.delivery_exception?.shortage}
          damage={verifyingPodTrip.delivery_exception?.damage}
          onClose={() => setVerifyingPodTrip(null)}
          onVerified={(updatedPod) => {
            setFeedback({
              id: verifyingPodTrip.id,
              text: `Proof of delivery for ${verifyingPodTrip.trip_number} marked as ${updatedPod.verification_status}. Rechecking billing readiness...`,
              error: false,
            });
            setReload((v) => v + 1);
          }}
        />
      )}
    </Box>
  );
}

function BillingTrip({
  trip,
  canPrepare,
  busy,
  correction,
  feedback,
  onCorrect,
  onVerifyPod,
  onSubmit,
  onPrepare,
}: {
  trip: Trip;
  canPrepare: boolean;
  busy: string | null;
  correction: Correction | null;
  feedback: { text: string; error: boolean } | null;
  onCorrect: (value: Correction | null) => void;
  onVerifyPod: (trip: Trip) => void;
  onSubmit: (
    event: FormEvent<HTMLFormElement>,
    trip: Trip,
    correction: Correction,
  ) => void;
  onPrepare: () => void;
}) {
  const { t } = useLanguage();
  const showChecks = trip.state !== "INVOICED";
  const hasChecks =
    showChecks &&
    (trip.blockers.length > 0 ||
      trip.delivery_exception?.shortage ||
      trip.delivery_exception?.damage ||
      trip.cost_holds.length > 0);
  return (
    <Box
      component="article"
      sx={{ ...panel, overflow: "hidden", overflowWrap: "anywhere" }}
    >
      <Box
        component="header"
        sx={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 1,
          px: { xs: 1.5, sm: 2 },
          py: 1.25,
          bgcolor: "#F4F7F1",
          borderBottom: "1px solid",
          borderColor: "divider",
        }}
      >
        <Box
          sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 0 }}
        >
          <Box sx={iconTile}>
            <ClipboardCheck size={18} aria-hidden />
          </Box>
          <Box>
            <Typography
              component="h3"
              sx={{ fontSize: "1rem", fontWeight: 750 }}
            >
              {trip.trip_number}
            </Typography>
            <Typography sx={muted}>
              {trip.origin} → {trip.destination}
            </Typography>
          </Box>
        </Box>
        <Box
          sx={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            gap: 1,
          }}
        >
          <Typography sx={muted}>
            {t("Delivered ")}
            <time dateTime={trip.delivered_at}>
              {timestamp.format(new Date(trip.delivered_at))}
            </time>
          </Typography>
          <StateBadge state={trip.state} />
        </Box>
      </Box>

      <Box
        sx={{
          display: "grid",
          alignItems: "start",
          gap: 1.25,
          p: { xs: 1.5, sm: 2 },
          ...(trip.shipments.length > 0 && {
            [wide]: {
              gridTemplateColumns: "minmax(0, 1.65fr) minmax(260px, 1fr)",
            },
          }),
        }}
      >
        {trip.shipments.length > 0 && (
          <Box
            sx={{
              minWidth: 0,
              bgcolor: "#FAFBF8",
              border: "1px solid",
              borderColor: "divider",
              borderRadius: 1.75,
              overflow: "hidden",
            }}
          >
            <Box
              sx={{
                ...shipmentGrid,
                px: 1.25,
                py: 0.75,
                bgcolor: "#F4F7F1",
                color: "#53685C",
                fontSize: ".8125rem",
                fontWeight: 700,
              }}
            >
              <Box>{t("Shipment and customer")}</Box>
              <Box
                aria-hidden
                sx={{ display: "none", [medium]: { display: "block" } }}
              >
                {t("Amount")}
              </Box>
              <Box
                aria-hidden
                sx={{ display: "none", [medium]: { display: "block" } }}
              >
                {t("Status")}
              </Box>
            </Box>
            <Box component="ul" sx={{ p: 0, m: 0, listStyle: "none" }}>
              {trip.shipments.map((order) => (
                <Box
                  component="li"
                  key={order.id}
                  sx={{
                    ...shipmentGrid,
                    px: 1.25,
                    py: 1,
                    borderTop: "1px solid",
                    borderColor: "divider",
                  }}
                >
                  <Box sx={{ minWidth: 0 }}>
                    <Typography sx={{ fontSize: ".875rem", fontWeight: 750 }}>
                      {order.order_number} · {order.customer}
                    </Typography>
                    <Blockers
                      reasons={order.blockers.filter(
                        (reason) => !trip.blockers.includes(reason),
                      )}
                    />
                    {order.invoice_number && (
                      <Button
                        component={Link}
                        href={`/fleet/customer-invoices?invoice=${encodeURIComponent(order.invoice_number)}`}
                        size="small"
                        endIcon={<ArrowRight size={14} aria-hidden />}
                        sx={{ px: 0, mt: 0.25 }}
                      >
                        {order.invoice_status === "DRAFT"
                          ? t("Review draft")
                          : t("Open invoice")}
                      </Button>
                    )}
                    {canPrepare && order.needs_rate && (
                      <Button
                        size="small"
                        variant="outlined"
                        disabled={Boolean(busy)}
                        sx={{ mt: 0.5 }}
                        onClick={() =>
                          onCorrect({
                            tripId: trip.id,
                            field: "agreed_amount",
                            orderId: order.id,
                          })
                        }
                      >
                        {t("Record agreed freight")}
                      </Button>
                    )}
                  </Box>
                  <Box>
                    <Typography
                      sx={{
                        ...muted,
                        [medium]: {
                          position: "absolute",
                          height: "1px",
                          width: "1px",
                          overflow: "hidden",
                          clipPath: "inset(50%)",
                        },
                      }}
                    >
                      {t("Amount")}
                    </Typography>
                    <Typography
                      sx={{
                        fontSize: ".875rem",
                        fontWeight: 750,
                        fontVariantNumeric: "tabular-nums",
                      }}
                    >
                      {currency(order.amount)}
                    </Typography>
                  </Box>
                  <Box>
                    <StateBadge state={order.state} />
                  </Box>
                </Box>
              ))}
            </Box>
          </Box>
        )}

        <Box sx={{ minWidth: 0, display: "grid", gap: 0.875 }}>
          {hasChecks && (
            <Box
              sx={{
                bgcolor: "#FDF5E8",
                border: "1px solid #EEE0CC",
                borderRadius: 1.75,
                p: 1.25,
                color: "#794310",
              }}
            >
              <Typography
                component="h4"
                sx={{ fontSize: ".875rem", fontWeight: 750 }}
              >
                {t("Billing holds")}
              </Typography>
              <Blockers reasons={trip.blockers} />
              {trip.delivery_exception?.shortage && (
                <Typography sx={{ mt: 0.5, fontSize: ".8125rem" }}>
                  {t("Reported shortage · ")}
                  {trip.delivery_exception.shortage}
                </Typography>
              )}
              {trip.delivery_exception?.damage && (
                <Typography sx={{ mt: 0.5, fontSize: ".8125rem" }}>
                  {t("Reported damage · ")}
                  {trip.delivery_exception.damage}
                </Typography>
              )}
              {trip.cost_holds.length > 0 && (
                <Box component="ul" sx={{ m: 0, p: 0, listStyle: "none" }}>
                  {trip.cost_holds.map((hold) => (
                    <Box
                      component="li"
                      key={hold.id}
                      sx={{
                        display: "flex",
                        flexWrap: "wrap",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: 0.75,
                        pt: 0.75,
                      }}
                    >
                      <Typography sx={{ fontSize: ".8125rem" }}>
                        {hold.description}
                      </Typography>
                      {canPrepare && (
                        <Button
                          size="small"
                          variant="outlined"
                          disabled={Boolean(busy)}
                          onClick={() =>
                            onCorrect({
                              tripId: trip.id,
                              field: "followup_id",
                              followupId: hold.id,
                            })
                          }
                        >
                          {t("Review hold")}
                        </Button>
                      )}
                    </Box>
                  ))}
                </Box>
              )}
            </Box>
          )}
          <Box
            component="dl"
            sx={{
              m: 0,
              display: "grid",
              gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
              gap: 1,
              p: 1.25,
              bgcolor: "#F4F7F1",
              borderRadius: 1.75,
            }}
          >
            {[
              ["Approved recorded costs", trip.approved_cost],
              ["Estimated margin", trip.estimated_margin],
            ].map(([label, value]) => (
              <Box key={label}>
                <Typography component="dt" sx={muted}>
                  {label}
                </Typography>
                <Typography
                  component="dd"
                  sx={{
                    m: 0,
                    mt: 0.25,
                    fontSize: ".9375rem",
                    fontWeight: 750,
                    fontVariantNumeric: "tabular-nums",
                  }}
                >
                  {currency(value)}
                </Typography>
              </Box>
            ))}
          </Box>
        </Box>
      </Box>

      <Box
        sx={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          gap: 0.75,
          px: { xs: 1.5, sm: 2 },
          py: 1,
          bgcolor: "#FAFBF8",
          borderTop: "1px solid",
          borderColor: "divider",
        }}
      >
        <Button
          component={Link}
          href={tripLink(trip)}
          variant="outlined"
          size="small"
          endIcon={<ArrowRight size={14} aria-hidden />}
        >
          {t("Open trip")}
        </Button>
        {canPrepare && trip.pod_info && (
          <Button
            variant={
              trip.pod_info.verification_status === "APPROVED"
                ? "outlined"
                : "contained"
            }
            size="small"
            disabled={Boolean(busy)}
            onClick={() => onVerifyPod(trip)}
            startIcon={<ClipboardCheck size={14} aria-hidden />}
            sx={{
              fontWeight: 700,
              ...(trip.pod_info.verification_status === "APPROVED"
                ? { borderColor: "#A7D0BE", color: "#174C35" }
                : trip.pod_info.verification_status === "REJECTED"
                  ? {
                      bgcolor: "#FCE7E7",
                      color: "#991B1B",
                      "&:hover": { bgcolor: "#FCA5A5" },
                    }
                  : {
                      bgcolor: "#FEF3C7",
                      color: "#92400E",
                      "&:hover": { bgcolor: "#FDE68A" },
                    }),
            }}
          >
            {trip.pod_info.verification_status === "APPROVED"
              ? t("POD Approved")
              : trip.pod_info.verification_status === "REJECTED"
                ? t("POD Rejected · Re-verify")
                : t("Verify POD & Claims")}
          </Button>
        )}
        {canPrepare && trip.needs_receiver && (
          <Button
            variant="outlined"
            size="small"
            disabled={Boolean(busy)}
            onClick={() =>
              onCorrect({ tripId: trip.id, field: "receiver_name" })
            }
          >
            {t("Record receiver")}
          </Button>
        )}
        {canPrepare && trip.needs_exception_review && (
          <Button
            variant="outlined"
            size="small"
            disabled={Boolean(busy)}
            onClick={() =>
              onCorrect({ tripId: trip.id, field: "exception_review" })
            }
          >
            {t("Review delivery exception")}
          </Button>
        )}
        {canPrepare && trip.can_retry && (
          <Button
            variant="contained"
            disableElevation
            size="small"
            disabled={Boolean(busy)}
            onClick={onPrepare}
            sx={{ ml: { sm: "auto" } }}
          >
            {busy === trip.id && !correction
              ? t("Preparing…")
              : t("Prepare drafts")}
          </Button>
        )}
      </Box>
      {canPrepare && correction && (
        <CorrectionForm
          key={
            correction.field +
            (correction.orderId ?? correction.followupId ?? "")
          }
          correction={correction}
          busy={Boolean(busy)}
          onSubmit={(event) => onSubmit(event, trip, correction)}
          onClose={() => onCorrect(null)}
        />
      )}
      {feedback && (
        <Alert
          severity={feedback.error ? "error" : "success"}
          role={feedback.error ? "alert" : "status"}
          sx={{ mx: { xs: 1.5, sm: 2 }, my: 1.25 }}
        >
          {feedback.text}
        </Alert>
      )}
    </Box>
  );
}

function CorrectionForm({
  correction,
  busy,
  onSubmit,
  onClose,
}: {
  correction: Correction;
  busy: boolean;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onClose: () => void;
}) {
  const { t } = useLanguage();
  const { field } = correction;
  const amount = field === "agreed_amount";
  const titles: Record<Correction["field"], string> = {
    agreed_amount: "Record agreed freight",
    receiver_name: "Record receiver",
    exception_review: "Review delivery exception",
    followup_id: "Review expense hold",
  };
  return (
    <Box
      component="form"
      onSubmit={onSubmit}
      sx={{
        bgcolor: "#F6F8F3",
        px: { xs: 1.5, sm: 2 },
        py: 1.25,
        borderTop: "1px solid",
        borderColor: "divider",
      }}
    >
      <Typography
        component="h4"
        sx={{ mb: 1.25, fontSize: ".9375rem", fontWeight: 750 }}
      >
        {titles[field]}
      </Typography>
      <Box
        sx={{
          display: "grid",
          gap: 1.25,
          ...(field !== "exception_review" && {
            [medium]: { gridTemplateColumns: "repeat(2, minmax(0, 1fr))" },
          }),
          "& .MuiOutlinedInput-root": { bgcolor: "#FFFFFF" },
        }}
      >
        {field === "followup_id" && (
          <UiSelect
            name="followup_action"
            aria-label="Expense follow-up decision"
          >
            <option value="resolve">{t("Mark resolved")}</option>
            <option value="waive">{t("Waive with reason")}</option>
          </UiSelect>
        )}
        {(amount || field === "receiver_name") && (
          <TextField
            size="small"
            autoFocus
            name="value"
            required
            label={
              amount
                ? t("Agreed freight amount (₹)")
                : t("Receiver name from delivery records")
            }
            type={amount ? "number" : "text"}
            slotProps={{
              htmlInput: {
                maxLength: 160,
                ...(amount && { min: "0.01", step: "0.01" }),
              },
            }}
          />
        )}
        <TextField
          size="small"
          autoFocus={!amount && field !== "receiver_name"}
          name="reason"
          required
          label={
            field === "exception_review"
              ? t("Review outcome for the reported shortage or damage")
              : t("Source or reason for the correction")
          }
          slotProps={{ htmlInput: { maxLength: 500 } }}
        />
      </Box>
      <Box
        sx={{
          display: "flex",
          justifyContent: "flex-end",
          flexWrap: "wrap",
          gap: 0.75,
          mt: 1.25,
        }}
      >
        <Button type="button" size="small" disabled={busy} onClick={onClose}>
          {t("Cancel")}
        </Button>
        <Button
          type="submit"
          variant="contained"
          size="small"
          disableElevation
          disabled={busy}
        >
          {busy ? t("Saving…") : t("Save and check billing")}
        </Button>
      </Box>
    </Box>
  );
}
