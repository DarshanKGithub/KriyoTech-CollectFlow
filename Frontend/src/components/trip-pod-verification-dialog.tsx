"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import { useState, type FormEvent } from "react";
import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  TextField,
  Typography,
} from "@mui/material";
import {
  CheckCircle2,
  Download,
  FileText,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { apiFetch } from "@/lib/api";

export type PodInfo = {
  id: number;
  receiver_name: string;
  verification_status: "PENDING" | "APPROVED" | "REJECTED";
  verification_notes?: string;
  shortage_claim_amount?: string;
  damage_claim_amount?: string;
  has_claims?: boolean;
};

type Props = {
  tripId: string;
  tripNumber: string;
  podInfo: PodInfo | null;
  shortage?: string;
  damage?: string;
  onClose: () => void;
  onVerified: (updatedPod: PodInfo) => void;
};

export function TripPodVerificationDialog({
  tripId,
  tripNumber,
  podInfo,
  shortage,
  damage,
  onClose,
  onVerified,
}: Props) {
  const { t } = useLanguage();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notes, setNotes] = useState(podInfo?.verification_notes || "");
  const [shortageClaim, setShortageClaim] = useState(
    podInfo?.shortage_claim_amount || "0.00",
  );
  const [damageClaim, setDamageClaim] = useState(
    podInfo?.damage_claim_amount || "0.00",
  );
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  const status = podInfo?.verification_status || "PENDING";

  async function handleVerify(decision: "APPROVED" | "REJECTED") {
    if (decision === "REJECTED" && !notes.trim()) {
      setError(
        "Please provide verification notes explaining why this POD is rejected.",
      );
      return;
    }

    setBusy(true);
    setError("");

    try {
      const response = await apiFetch(`/fleet/trips/${tripId}/pod/verify`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          status: decision,
          notes: notes.trim(),
          shortage_claim_amount: shortageClaim.trim() || "0",
          damage_claim_amount: damageClaim.trim() || "0",
        }),
      });

      const body = await response.json();
      if (!response.ok) {
        throw new Error(
          body?.error?.message ||
            body?.error ||
            body?.notes ||
            "Verification failed",
        );
      }

      onVerified({
        id: body.id,
        receiver_name: body.receiver_name || podInfo?.receiver_name || "",
        verification_status: body.verification_status,
        verification_notes: body.verification_notes,
        shortage_claim_amount: body.shortage_claim_amount,
        damage_claim_amount: body.damage_claim_amount,
        has_claims:
          Number(body.shortage_claim_amount) > 0 ||
          Number(body.damage_claim_amount) > 0,
      });
      onClose();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to record POD verification",
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleDownloadPdf() {
    if (downloadingPdf) return;
    setDownloadingPdf(true);
    try {
      const response = await apiFetch(`/fleet/trips/${tripId}/pod`);
      if (!response.ok) throw new Error("Could not download POD PDF");
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `POD-${tripNumber}.pdf`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to download POD PDF",
      );
    } finally {
      setDownloadingPdf(false);
    }
  }

  return (
    <Dialog
      open
      fullWidth
      maxWidth="sm"
      onClose={busy ? undefined : onClose}
      aria-labelledby="pod-verify-title"
    >
      <DialogTitle
        id="pod-verify-title"
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          bgcolor: "#F0F6ED",
          px: 2.5,
          py: 1.5,
        }}
      >
        <Box>
          <Typography
            component="span"
            sx={{
              display: "block",
              fontSize: "1.125rem",
              fontWeight: 750,
              color: "#18382e",
            }}
          >
            {t("Verify Proof of Delivery")}
          </Typography>
          <Typography component="span" variant="caption" color="text.secondary">
            {t("Trip: ")}
            {tripNumber}
          </Typography>
        </Box>
        <Chip
          size="small"
          label={
            status === "APPROVED"
              ? t("Approved")
              : status === "REJECTED"
                ? t("Rejected")
                : t("Pending Verification")
          }
          sx={{
            fontWeight: 700,
            bgcolor:
              status === "APPROVED"
                ? "#E2F0E5"
                : status === "REJECTED"
                  ? "#FCE7E7"
                  : "#FEF3C7",
            color:
              status === "APPROVED"
                ? "#174C35"
                : status === "REJECTED"
                  ? "#991B1B"
                  : "#92400E",
          }}
        />
      </DialogTitle>

      <DialogContent
        dividers
        sx={{ p: 2.5, display: "flex", flexDirection: "column", gap: 2 }}
      >
        {error && (
          <Alert severity="error">
            <ProviderMessage message={error} />
          </Alert>
        )}

        {/* Delivery Details Summary */}
        <Box
          sx={{
            bgcolor: "#F8FAF8",
            border: "1px solid #E2EADE",
            borderRadius: 2,
            p: 2,
            display: "grid",
            gap: 1,
          }}
        >
          <Box
            sx={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            <Typography variant="body2" color="text.secondary">
              {t("Receiver Name:")}
            </Typography>
            <Typography variant="body2" sx={{ fontWeight: 700 }}>
              {podInfo?.receiver_name || t("Recorded on file")}
            </Typography>
          </Box>

          {(shortage || damage) && (
            <Box
              sx={{
                mt: 1,
                p: 1.5,
                bgcolor: "#FEF2F2",
                border: "1px solid #FCA5A5",
                borderRadius: 1.5,
              }}
            >
              <Box
                sx={{
                  display: "flex",
                  alignItems: "center",
                  gap: 1,
                  color: "#991B1B",
                  fontWeight: 700,
                  fontSize: "0.8125rem",
                }}
              >
                <ShieldAlert size={16} />
                {t(" Delivery Exceptions Reported by Driver")}
              </Box>
              {shortage && (
                <Typography
                  variant="caption"
                  sx={{ display: "block", mt: 0.5, color: "#7F1D1D" }}
                >
                  <strong>{t("Reported Shortage:")}</strong> {shortage}
                </Typography>
              )}
              {damage && (
                <Typography
                  variant="caption"
                  sx={{ display: "block", mt: 0.5, color: "#7F1D1D" }}
                >
                  <strong>{t("Reported Damage:")}</strong> {damage}
                </Typography>
              )}
            </Box>
          )}

          <Box sx={{ display: "flex", justifyContent: "flex-end", mt: 1 }}>
            <Button
              size="small"
              variant="outlined"
              startIcon={<Download size={14} />}
              disabled={downloadingPdf}
              onClick={handleDownloadPdf}
              sx={{ color: "#18382e", borderColor: "#A7D0BE" }}
            >
              {downloadingPdf ? t("Downloading…") : t("View Official POD PDF")}
            </Button>
          </Box>
        </Box>

        <Divider />

        {/* Claims and Audit Controls */}
        <Typography
          variant="subtitle2"
          sx={{ fontWeight: 750, color: "#18382e" }}
        >
          {t("Claims & Debit Note Linkage (Optional)")}
        </Typography>

        <Box sx={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 2 }}>
          <TextField
            size="small"
            label={t("Shortage Claim (₹)")}
            type="number"
            value={shortageClaim}
            onChange={(e) => setShortageClaim(e.target.value)}
            slotProps={{ htmlInput: { min: 0, step: "0.01" } }}
            helperText={t("Deducted from driver or billed to customer")}
          />
          <TextField
            size="small"
            label={t("Damage Claim (₹)")}
            type="number"
            value={damageClaim}
            onChange={(e) => setDamageClaim(e.target.value)}
            slotProps={{ htmlInput: { min: 0, step: "0.01" } }}
            helperText={t("Goods damage compensation claim")}
          />
        </Box>

        <TextField
          size="small"
          label={t("Verification Notes & Findings")}
          multiline
          minRows={3}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder={t(
            "e.g. Verified receiver seal and signature. Shortage noted and debit note issued.",
          )}
          helperText={t("Mandatory if rejecting the proof of delivery.")}
        />
      </DialogContent>

      <DialogActions sx={{ px: 2.5, py: 1.5, justifyContent: "space-between" }}>
        <Button variant="outlined" onClick={onClose} disabled={busy}>
          {t("Close")}
        </Button>
        <Box sx={{ display: "flex", gap: 1 }}>
          <Button
            variant="outlined"
            color="error"
            startIcon={<XCircle size={16} />}
            disabled={busy}
            onClick={() => handleVerify("REJECTED")}
          >
            {busy ? t("Saving…") : t("Reject POD")}
          </Button>
          <Button
            variant="contained"
            color="success"
            startIcon={<CheckCircle2 size={16} />}
            disabled={busy}
            onClick={() => handleVerify("APPROVED")}
            sx={{ bgcolor: "#059669", "&:hover": { bgcolor: "#047857" } }}
          >
            {busy ? t("Saving…") : t("Approve POD")}
          </Button>
        </Box>
      </DialogActions>
    </Dialog>
  );
}
