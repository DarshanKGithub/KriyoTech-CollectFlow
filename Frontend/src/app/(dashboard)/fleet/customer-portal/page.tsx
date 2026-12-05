"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  ButtonBase,
  Checkbox,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  InputAdornment,
  MenuItem,
  TextField,
  Typography,
} from "@mui/material";
import {
  CircleCheck,
  Clock3,
  Copy,
  Link2,
  Link2Off,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useListPagination } from "@/components/list-pagination";
import { ContentSkeleton } from "@/components/content-skeleton";
import { EmptyState } from "@/components/empty-state";

type ShipmentLink = {
  id: string;
  trip: string;
  expires_at: string;
  revoked: boolean;
};
type ShipmentTrip = { id: string; trip_number: string };
type CreatedLink = {
  id: string;
  url: string;
  trip: string;
  expires_at: string;
};
const linkStatus = (link: ShipmentLink, now: number) =>
  link.revoked
    ? "Revoked"
    : Date.parse(link.expires_at) <= now
      ? "Expired"
      : "Active";

const states = {
  Active: { bgcolor: "#E2F0E5", color: "#174C35", icon: CircleCheck },
  Expired: { bgcolor: "#F8ECD9", color: "#794310", icon: Clock3 },
  Revoked: { bgcolor: "#EEF0ED", color: "#48564D", icon: Link2Off },
};
const statuses = [
  {
    value: "",
    label: "All links",
    icon: Link2,
    bgcolor: "#E5EFE6",
    color: "#214735",
  },
  { value: "Active", label: "Active", ...states.Active },
  { value: "Expired", label: "Expired", ...states.Expired },
  { value: "Revoked", label: "Revoked", ...states.Revoked },
] as const;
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
const wide = "@container customer-portal (min-width: 800px)";
const registerRow = {
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  alignItems: "start",
  px: { xs: 1.5, sm: 2 },
  gap: { xs: 1, sm: 1.5 },
  [wide]: {
    gridTemplateColumns:
      "minmax(0, 1.25fr) minmax(110px, .65fr) minmax(0, 1fr) 225px",
    alignItems: "center",
  },
};
const mobileLabel = {
  ...muted,
  fontSize: ".75rem",
  fontWeight: 700,
  [wide]: { display: "none" },
};
const dialogTitle = {
  display: "flex",
  alignItems: "center",
  gap: 1.25,
  bgcolor: "#F4F7F1",
  color: "#20372B",
  fontWeight: 750,
};

export default function ShipmentLinksPage() {
  const { t } = useLanguage();
  const [links, setLinks] = useState<ShipmentLink[]>([]);
  const [trips, setTrips] = useState<ShipmentTrip[]>([]);
  const [trip, setTrip] = useState("");
  const [created, setCreated] = useState<CreatedLink | null>(null);
  const [dialog, setDialog] = useState<"create" | "share" | null>(null);
  const [revokeTarget, setRevokeTarget] = useState<ShipmentLink | null>(null);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("");
  const [dialogError, setDialogError] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [consent, setConsent] = useState(false);
  const [consentNote, setConsentNote] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await apiFetch("/fleet/shipment-links");
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.error || "Could not load shipment links.");
      setLinks(data.links);
      setTrips(data.trips);
      setLoaded(true);
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Could not load shipment links.",
      );
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  async function create() {
    if (busy || !trip || (hasContact && (!consent || !consentNote.trim())))
      return;
    setBusy(true);
    setMessage("");
    setDialogError("");
    try {
      const response = await apiFetch("/fleet/shipment-links", {
        method: "POST",
        body: JSON.stringify({
          trip_id: trip,
          notify_email: email,
          notify_phone: phone,
          customer_consented: consent,
          consent_note: consentNote,
        }),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.error || "Could not create shipment link.");
      const shipment =
        trips.find((item) => item.id === trip)?.trip_number ?? "";
      setCreated({
        id: data.id,
        url: data.url,
        trip: shipment,
        expires_at: data.expires_at,
      });
      setLinks((current) => [
        {
          id: data.id,
          trip: shipment,
          expires_at: data.expires_at,
          revoked: false,
        },
        ...current,
      ]);
      setDialog("share");
      await load();
    } catch (cause) {
      setDialogError(
        cause instanceof Error ? cause.message : "Could not create link.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function revoke(id: string) {
    if (busy) return;
    setBusy(true);
    setDialogError("");
    setMessage("");
    try {
      const response = await apiFetch("/fleet/shipment-links", {
        method: "DELETE",
        body: JSON.stringify({ id }),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(data.error || "Could not revoke shipment link.");
      setLinks((current) =>
        current.map((link) =>
          link.id === id ? { ...link, revoked: true } : link,
        ),
      );
      if (created?.id === id) setCreated(null);
      setRevokeTarget(null);
      await load();
      setMessage("Shipment link revoked.");
    } catch (cause) {
      setDialogError(
        cause instanceof Error ? cause.message : "Could not revoke link.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function copyLink() {
    if (!created) return;
    try {
      await navigator.clipboard.writeText(created.url);
      setDialogError("");
      setMessage("Link copied to clipboard.");
    } catch {
      setDialogError("Select the link and copy it manually.");
    }
  }

  const now = Date.now();
  const query = search.trim().toLowerCase();
  const hasFilters = Boolean(query || filter);
  const filtered = links.filter(
    (link) =>
      (!filter || linkStatus(link, now) === filter) &&
      link.trip.toLowerCase().includes(query),
  );
  const page = useListPagination(
    filtered,
    `${filter}:${query}`,
    "Tracking links",
  );
  const hasContact = Boolean(email.trim() || phone.trim());

  function openDialog(next: "create" | "share") {
    setDialogError("");
    setMessage("");
    if (next === "create") {
      setTrip("");
      setEmail("");
      setPhone("");
      setConsent(false);
      setConsentNote("");
    }
    setDialog(next);
  }

  return (
    <Box
      component="main"
      sx={{
        minWidth: 0,
        flex: 1,
        display: "flex",
        flexDirection: "column",
        gap: { xs: 1.5, sm: 2 },
        px: { xs: 1.5, sm: 2.5, lg: 3 },
        py: { xs: 1.5, sm: 2.5 },
        bgcolor: "#FAF9F5",
        color: "#20372B",
        containerType: "inline-size",
        containerName: "customer-portal",
      }}
    >
      <Box
        component="header"
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 1.5,
          minHeight: { sm: 110 },
          borderRadius: 2.5,
          px: { xs: 2, sm: 3 },
          py: { xs: 2, sm: 2.5 },
          color: "#FFFFFF",
          background:
            "radial-gradient(ellipse at 92% 0%, #356147, transparent 61%), linear-gradient(110deg, #193B2B, #234A37)",
        }}
      >
        <Box>
          <Typography
            component="h1"
            sx={{
              fontSize: { xs: "1.5rem", sm: "2rem" },
              fontWeight: 750,
              letterSpacing: "-.035em",
              lineHeight: 1.15,
            }}
          >
            {t("Customer Portal")}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: ".875rem", color: "#D7E9DC" }}>
            {t(
              "Share shipment tracking links and manage access to delivery updates.",
            )}
          </Typography>
        </Box>
        <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1 }}>
          <Button
            variant="outlined"
            startIcon={<RefreshCw size={16} aria-hidden />}
            disabled={loading || busy}
            onClick={() => void load()}
            sx={{
              color: "#FFFFFF",
              borderColor: "#86A592",
              "&:hover": { bgcolor: "#FFFFFF18" },
              "&.Mui-disabled": { color: "#CADAD0", borderColor: "#6E927C" },
            }}
          >
            {loading && loaded ? t("Refreshing…") : t("Refresh")}
          </Button>
          <Button
            variant="contained"
            disableElevation
            startIcon={<Plus size={17} aria-hidden />}
            disabled={loading || busy}
            aria-haspopup="dialog"
            onClick={() => openDialog("create")}
            sx={{
              bgcolor: "#ECF4E9",
              color: "#193B2B",
              "&:hover": { bgcolor: "#FFFFFF" },
              "&.Mui-disabled": { bgcolor: "#FFFFFF20", color: "#CADAD0" },
            }}
          >
            {t("Create tracking link")}
          </Button>
        </Box>
      </Box>

      <Box
        role="group"
        aria-label={t("Filter links by status")}
        sx={{
          display: "grid",
          gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
          gap: { xs: 1, sm: 1.5 },
          "@container customer-portal (min-width: 630px)": {
            gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
          },
        }}
      >
        {statuses.map(({ value, label, icon: Icon, bgcolor, color }) => (
          <ButtonBase
            key={value}
            type="button"
            disabled={!loaded}
            aria-pressed={filter === value}
            onClick={() => setFilter(filter === value ? "" : value)}
            sx={{
              ...panel,
              minHeight: 62,
              justifyContent: "flex-start",
              gap: 1,
              p: { xs: 1, sm: 1.5 },
              textAlign: "left",
              "&:hover": { bgcolor: "#F4F7F0" },
              "&[aria-pressed=true]": {
                bgcolor: "#F0F7EF",
                borderColor: "#ABCBB5",
                boxShadow: "inset 0 -2px #16734A",
              },
              "&.Mui-focusVisible": {
                outline: "2px solid #16734A",
                outlineOffset: -2,
              },
            }}
          >
            <Box
              component="span"
              sx={{
                ...iconTile,
                width: { xs: 28, sm: 36 },
                height: { xs: 28, sm: 36 },
                bgcolor,
                color,
              }}
            >
              <Icon size={17} aria-hidden />
            </Box>
            <Box component="span" sx={{ minWidth: 0 }}>
              <Typography
                component="span"
                sx={{ ...muted, display: "block", fontWeight: 650 }}
              >
                {label}
              </Typography>
              <Typography
                component="span"
                sx={{
                  display: "block",
                  mt: 0.25,
                  fontSize: "1.25rem",
                  fontWeight: 750,
                  lineHeight: 1.1,
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                {loaded
                  ? number.format(
                      value
                        ? links.filter(
                            (link) => linkStatus(link, now) === value,
                          ).length
                        : links.length,
                    )
                  : "—"}
              </Typography>
            </Box>
          </ButtonBase>
        ))}
      </Box>

      {error && (
        <Alert severity={loaded ? "warning" : "error"}>
          <ProviderMessage message={error} />
          {loaded ? t(" Showing the last loaded links.") : ""}
        </Alert>
      )}
      {message && dialog !== "share" && (
        <Alert severity="success" onClose={() => setMessage("")}>
          <ProviderMessage message={message} />
        </Alert>
      )}

      <Box
        component="section"
        aria-labelledby="shipment-link-register"
        aria-busy={loading}
        sx={{ ...panel, overflow: "hidden" }}
      >
        <Box
          component="header"
          sx={{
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
              id="shipment-link-register"
              component="h2"
              sx={{ fontSize: "1.0625rem", fontWeight: 750 }}
            >
              {t("Shipment tracking links")}
            </Typography>
            {loaded && (
              <Typography aria-live="polite" sx={muted}>
                {hasFilters
                  ? t("{value1} of {value2} links", {
                      value1: String(number.format(filtered.length)),
                      value2: String(number.format(links.length)),
                    })
                  : `${number.format(links.length)} ${links.length === 1 ? "link" : "links"}`}
              </Typography>
            )}
          </Box>
          <Box
            sx={{
              flex: "1 1 290px",
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "flex-end",
              gap: 1,
            }}
          >
            <TextField
              size="small"
              placeholder={t("Search by trip number")}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              slotProps={{
                htmlInput: { "aria-label": "Search by trip number" },
                input: {
                  startAdornment: (
                    <InputAdornment position="start">
                      <Search size={16} aria-hidden />
                    </InputAdornment>
                  ),
                },
              }}
              sx={{
                minWidth: 0,
                flex: "1 1 185px",
                [wide]: { flex: "0 1 290px" },
              }}
            />
            {hasFilters && (
              <Button
                size="small"
                onClick={() => {
                  setSearch("");
                  setFilter("");
                }}
              >
                {t("Clear filters")}
              </Button>
            )}
          </Box>
        </Box>

        {loading && !loaded ? (
          <ContentSkeleton
            variant="table"
            rows={5}
            label={t("Loading shipment links")}
          />
        ) : page.rows.length ? (
          <>
            <Box
              role="table"
              aria-labelledby="shipment-link-register"
              sx={{ borderTop: "1px solid", borderColor: "divider" }}
            >
              <Box
                role="rowgroup"
                sx={{
                  position: "absolute",
                  width: "1px",
                  height: "1px",
                  overflow: "hidden",
                  clipPath: "inset(50%)",
                  [wide]: {
                    position: "static",
                    width: "auto",
                    height: "auto",
                    clipPath: "none",
                  },
                }}
              >
                <Box
                  role="row"
                  sx={{
                    ...registerRow,
                    py: 0.9,
                    bgcolor: "#F4F7F1",
                    color: "#53685C",
                    fontSize: ".8125rem",
                    fontWeight: 700,
                  }}
                >
                  {["Shipment", "Access status", "Expiry", "Actions"].map(
                    (label) => (
                      <Box role="columnheader" key={label}>
                        {label}
                      </Box>
                    ),
                  )}
                </Box>
              </Box>
              <Box role="rowgroup">
                {page.rows.map((link) => {
                  const status = linkStatus(link, now);
                  const tone = states[status];
                  return (
                    <Box
                      role="row"
                      key={link.id}
                      sx={{
                        ...registerRow,
                        py: 1.25,
                        overflowWrap: "anywhere",
                        "& + &": {
                          borderTop: "1px solid",
                          borderColor: "divider",
                        },
                        [wide]: {
                          ...registerRow[wide],
                          py: 1.1,
                          "&:hover": { bgcolor: "#F8FAF6" },
                        },
                      }}
                    >
                      <Box
                        role="rowheader"
                        sx={{
                          display: "flex",
                          alignItems: "center",
                          gap: 1,
                          gridColumn: "1 / -1",
                          [wide]: { gridColumn: "auto" },
                        }}
                      >
                        <Box sx={iconTile}>
                          <Link2 size={17} aria-hidden />
                        </Box>
                        <Typography
                          sx={{ fontSize: ".9375rem", fontWeight: 750 }}
                        >
                          {link.trip}
                        </Typography>
                      </Box>
                      <Box role="cell">
                        <Typography
                          aria-hidden
                          sx={{ ...mobileLabel, mb: 0.25 }}
                        >
                          {t("Access status")}
                        </Typography>
                        <Chip
                          size="small"
                          label={status}
                          sx={{
                            bgcolor: tone.bgcolor,
                            color: tone.color,
                            fontWeight: 700,
                          }}
                        />
                      </Box>
                      <Box role="cell">
                        <Typography aria-hidden sx={mobileLabel}>
                          {t("Expiry")}
                        </Typography>
                        {status === "Revoked" ? (
                          <Typography sx={muted}>
                            {t("Access turned off")}
                          </Typography>
                        ) : (
                          <Typography
                            component="time"
                            dateTime={link.expires_at}
                            sx={{ fontSize: ".875rem", fontWeight: 650 }}
                          >
                            {timestamp.format(new Date(link.expires_at))}
                          </Typography>
                        )}
                      </Box>
                      <Box
                        role="cell"
                        sx={{
                          display: "flex",
                          flexWrap: "wrap",
                          alignItems: "center",
                          gap: 0.5,
                          gridColumn: "1 / -1",
                          [wide]: { gridColumn: "auto" },
                        }}
                      >
                        {status === "Active" && (
                          <>
                            {created?.id === link.id && (
                              <Button
                                size="small"
                                aria-haspopup="dialog"
                                onClick={() => openDialog("share")}
                              >
                                {t("View link")}
                              </Button>
                            )}
                            <Button
                              size="small"
                              variant="outlined"
                              color="error"
                              disabled={busy || loading}
                              aria-haspopup="dialog"
                              onClick={() => {
                                setDialogError("");
                                setRevokeTarget(link);
                              }}
                            >
                              {t("Revoke access")}
                            </Button>
                          </>
                        )}
                      </Box>
                    </Box>
                  );
                })}
              </Box>
            </Box>
            {filtered.length > 10 && page.controls}
          </>
        ) : (
          <Box sx={{ borderTop: "1px solid", borderColor: "divider" }}>
            {!loaded ? (
              <EmptyState
                kind="error"
                title={t("Could not load tracking links")}
                actionLabel={t("Retry")}
                onAction={() => void load()}
              />
            ) : hasFilters ? (
              <EmptyState
                kind="search"
                title={t("No matching links")}
                description={t("Try a different trip number or status.")}
              />
            ) : (
              <EmptyState
                title={t("No tracking links yet")}
                description={t(
                  "Create a tracking link to share a delivery with a customer.",
                )}
              />
            )}
          </Box>
        )}
      </Box>

      <Dialog
        open={Boolean(dialog)}
        onClose={() => {
          if (!busy) setDialog(null);
        }}
        fullWidth
        maxWidth="sm"
        aria-labelledby="tracking-dialog-title"
      >
        <DialogTitle id="tracking-dialog-title" sx={dialogTitle}>
          <Box component="span" sx={iconTile}>
            <Link2 size={18} aria-hidden />
          </Box>
          {dialog === "share"
            ? t("Share tracking link")
            : t("Create tracking link")}
        </DialogTitle>
        <DialogContent dividers>
          {dialogError && (
            <Alert severity="error" sx={{ mb: 1.5 }}>
              <ProviderMessage message={dialogError} />
            </Alert>
          )}
          {dialog === "share" && created ? (
            <Box sx={{ display: "grid", gap: 1.5 }}>
              <Box>
                <Typography sx={{ fontSize: ".9375rem", fontWeight: 750 }}>
                  {created.trip}
                </Typography>
                <Typography sx={muted}>
                  {t("Expires ")}
                  <time dateTime={created.expires_at}>
                    {timestamp.format(new Date(created.expires_at))}
                  </time>
                </Typography>
              </Box>
              <Alert severity="info">
                {t(
                  "Copy this link before leaving the page. Anyone with the link can view the shipment until it expires or is revoked.",
                )}
              </Alert>
              <TextField
                size="small"
                label={t("Customer tracking link")}
                value={created.url}
                onFocus={(event) => {
                  if (event.target instanceof HTMLInputElement)
                    event.target.select();
                }}
                slotProps={{ htmlInput: { readOnly: true } }}
              />
              {message && (
                <Alert severity="success" role="status">
                  <ProviderMessage message={message} />
                </Alert>
              )}
            </Box>
          ) : (
            dialog === "create" && (
              <Box
                id="create-tracking-link"
                component="form"
                onSubmit={(event) => {
                  event.preventDefault();
                  void create();
                }}
                sx={{ display: "grid", gap: 1.5 }}
              >
                <Alert
                  severity="info"
                  icon={<ShieldCheck size={19} aria-hidden />}
                >
                  {t(
                    "The link is valid for seven days. Share it only with the intended customer.",
                  )}
                </Alert>
                <TextField
                  select
                  size="small"
                  required
                  label={t("Shipment")}
                  value={trip}
                  onChange={(event) => setTrip(event.target.value)}
                >
                  {trips.map((item) => (
                    <MenuItem key={item.id} value={item.id}>
                      {item.trip_number}
                    </MenuItem>
                  ))}
                </TextField>
                {!trips.length && (
                  <Typography sx={muted}>
                    {t("No trips linked to customer orders are available.")}
                  </Typography>
                )}
                <Box
                  component="fieldset"
                  sx={{ border: 0, m: 0, p: 0, minWidth: 0 }}
                >
                  <Typography
                    component="legend"
                    sx={{ fontSize: ".875rem", fontWeight: 750, mb: 0.75 }}
                  >
                    {t("Customer notifications (optional)")}
                  </Typography>
                  <Box
                    sx={{
                      display: "grid",
                      gridTemplateColumns: {
                        xs: "minmax(0, 1fr)",
                        sm: "repeat(2, minmax(0, 1fr))",
                      },
                      gap: 1.25,
                      pt: 0.5,
                    }}
                  >
                    <TextField
                      size="small"
                      label={t("Customer email")}
                      type="email"
                      value={email}
                      onChange={(event) => setEmail(event.target.value)}
                    />
                    <TextField
                      size="small"
                      label={t("WhatsApp number")}
                      type="tel"
                      value={phone}
                      onChange={(event) => setPhone(event.target.value)}
                      placeholder="+919876543210"
                    />
                  </Box>
                </Box>
                {hasContact && (
                  <Box
                    sx={{
                      display: "grid",
                      gap: 1.25,
                      p: 1.25,
                      borderRadius: 1.75,
                      bgcolor: "#F6F8F3",
                      border: "1px solid #DBE6DC",
                    }}
                  >
                    <FormControlLabel
                      control={
                        <Checkbox
                          size="small"
                          checked={consent}
                          onChange={(event) => setConsent(event.target.checked)}
                        />
                      }
                      label={t(
                        "The customer agreed to receive shipment updates.",
                      )}
                      sx={{
                        m: 0,
                        "& .MuiFormControlLabel-label": {
                          fontSize: ".8125rem",
                          fontWeight: 650,
                        },
                      }}
                    />
                    <TextField
                      size="small"
                      required
                      label={t("How did the customer agree?")}
                      value={consentNote}
                      onChange={(event) => setConsentNote(event.target.value)}
                      placeholder={t("Call, email, or customer reference")}
                      sx={{
                        "& .MuiOutlinedInput-root": { bgcolor: "#FFFFFF" },
                      }}
                    />
                  </Box>
                )}
              </Box>
            )
          )}
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 1.5 }}>
          <Button disabled={busy} onClick={() => setDialog(null)}>
            {dialog === "share" ? t("Done") : t("Cancel")}
          </Button>
          {dialog === "share" ? (
            <Button
              variant="contained"
              disableElevation
              startIcon={<Copy size={16} aria-hidden />}
              onClick={() => void copyLink()}
            >
              {t("Copy link")}
            </Button>
          ) : (
            <Button
              variant="contained"
              disableElevation
              type="submit"
              form="create-tracking-link"
              disabled={
                busy ||
                !trip ||
                (hasContact && (!consent || !consentNote.trim()))
              }
            >
              {busy ? t("Creating…") : t("Create link")}
            </Button>
          )}
        </DialogActions>
      </Dialog>

      <Dialog
        open={Boolean(revokeTarget)}
        onClose={() => {
          if (!busy) setRevokeTarget(null);
        }}
        fullWidth
        maxWidth="sm"
        aria-labelledby="revoke-link-title"
      >
        <DialogTitle
          id="revoke-link-title"
          sx={{ ...dialogTitle, bgcolor: "#FDF3F0", color: "#932F36" }}
        >
          <Box
            component="span"
            sx={{ ...iconTile, bgcolor: "#F9E7E6", color: "#932F36" }}
          >
            <Link2Off size={18} aria-hidden />
          </Box>
          {t(" Revoke tracking link?")}
        </DialogTitle>
        <DialogContent dividers>
          {dialogError && (
            <Alert severity="error" sx={{ mb: 1.5 }}>
              <ProviderMessage message={dialogError} />
            </Alert>
          )}
          <Typography sx={{ fontSize: ".875rem" }}>
            {t("Anyone using this link for trip ")}
            <strong>{revokeTarget?.trip}</strong>
            {t(" will lose access immediately.")}
          </Typography>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 1.5 }}>
          <Button disabled={busy} onClick={() => setRevokeTarget(null)}>
            {t("Cancel")}
          </Button>
          <Button
            color="error"
            variant="contained"
            disableElevation
            disabled={busy || !revokeTarget}
            onClick={() => {
              if (revokeTarget) void revoke(revokeTarget.id);
            }}
          >
            {busy ? t("Revoking…") : t("Revoke link")}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
