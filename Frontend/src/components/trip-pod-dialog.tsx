"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import { useRef, useState, type FormEvent, type PointerEvent } from "react";
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
} from "@mui/material";
import { apiFetch } from "@/lib/api";

const field =
  "mt-1 block w-full rounded-lg border border-line bg-background px-3 py-2 text-sm";

export function TripPodDialog({
  tripId,
  tripNumber,
  onClose,
  onSaved,
}: {
  tripId: string;
  tripNumber: string;
  onClose: () => void;
  onSaved: (message: string) => void;
}) {
  const { t } = useLanguage();
  const canvas = useRef<HTMLCanvasElement>(null);
  const pointer = useRef<number | null>(null);
  const last = useRef<{ x: number; y: number } | null>(null);
  const [signed, setSigned] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  function draw(event: PointerEvent<HTMLCanvasElement>) {
    if (event.type === "pointerdown") {
      if (pointer.current !== null) return;
      event.currentTarget.setPointerCapture(event.pointerId);
      pointer.current = event.pointerId;
    }
    if (pointer.current !== event.pointerId) return;
    const element = event.currentTarget;
    const rect = element.getBoundingClientRect();
    const point = {
      x: ((event.clientX - rect.left) * element.width) / rect.width,
      y: ((event.clientY - rect.top) * element.height) / rect.height,
    };
    const context = element.getContext("2d");
    if (!context) return;
    if (last.current) {
      context.strokeStyle = "#17352c";
      context.lineWidth = 4;
      context.lineCap = "round";
      context.beginPath();
      context.moveTo(last.current.x, last.current.y);
      context.lineTo(point.x, point.y);
      context.stroke();
      setSigned(true);
    }
    last.current = point;
  }

  function stop(event: PointerEvent<HTMLCanvasElement>) {
    if (pointer.current !== event.pointerId) return;
    pointer.current = null;
    last.current = null;
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!signed || saving) return;
    const payload = new FormData(event.currentTarget);
    const photos = payload
      .getAll("photos")
      .filter(
        (entry): entry is File => entry instanceof File && entry.size > 0,
      );
    if (
      photos.length > 5 ||
      photos.some((photo) => photo.size > 5 * 1024 * 1024)
    ) {
      setError("Choose up to five photos, each under 5 MB.");
      return;
    }
    payload.delete("photos");
    for (const photo of photos) payload.append("photos", photo);
    setSaving(true);
    setError("");
    try {
      const element = canvas.current;
      const signature = element
        ? await new Promise<Blob | null>((resolve) =>
            element.toBlob(resolve, "image/png"),
          )
        : null;
      if (!signature)
        throw new Error("Could not capture the receiver signature.");
      payload.set("signature", signature, "receiver-signature.png");
      payload.set("epod", "1");
      const response = await apiFetch("/fleet/trips/" + tripId + "/complete", {
        method: "POST",
        body: payload,
      });
      const body = await response.json().catch(() => null);
      if (!response.ok)
        throw new Error(
          body?.error?.message || body?.error || "Could not finish delivery.",
        );
      const drafts =
        (body?.ar_drafts as
          | { order_number: string; invoice_number?: string; reason?: string }[]
          | undefined) ?? [];
      onSaved(
        [
          "Delivery finished and POD PDF saved.",
          ...drafts.map((item) =>
            item.invoice_number
              ? "Invoice draft " + item.invoice_number + " is ready for review."
              : "Billing review for " + item.order_number + ": " + item.reason,
          ),
        ].join(" "),
      );
    } catch (reason) {
      setError(
        reason instanceof Error ? reason.message : "Could not finish delivery.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog
      open
      fullWidth
      maxWidth="sm"
      onClose={saving ? undefined : onClose}
      aria-labelledby="trip-pod-title"
    >
      <form onSubmit={(event) => void submit(event)}>
        <DialogTitle id="trip-pod-title">
          {t("Proof of delivery · ")}
          {tripNumber}
        </DialogTitle>
        <DialogContent dividers>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-sm font-medium">
              {t("Receiver name")}
              <input
                className={field}
                name="delivery_signature_name"
                required
                maxLength={160}
              />
            </label>
            <label className="text-sm font-medium">
              {t("Ending odometer (optional)")}
              <input
                className={field}
                name="odometer_end"
                type="number"
                min="0"
                step="0.01"
              />
            </label>
            <label className="text-sm font-medium sm:col-span-2">
              {t("Delivery photos (optional)")}
              <input
                className={field}
                name="photos"
                type="file"
                accept="image/jpeg,image/png"
                multiple
              />
              <span className="text-xs text-muted-foreground">
                {t("Up to five JPEG or PNG files, 5 MB each.")}
              </span>
            </label>
            <label className="text-sm font-medium">
              {t("Shortage (optional)")}
              <textarea
                className={field}
                name="shortage"
                rows={2}
                maxLength={500}
                placeholder={t("Item and quantity missing")}
              />
            </label>
            <label className="text-sm font-medium">
              {t("Damage (optional)")}
              <textarea
                className={field}
                name="damage"
                rows={2}
                maxLength={500}
                placeholder={t("Item and condition")}
              />
            </label>
          </div>
          <div className="mt-4 flex items-center justify-between">
            <span id="pod-signature-label" className="text-sm font-semibold">
              {t("Receiver signature")}
            </span>
            <Button
              type="button"
              size="small"
              disabled={!signed || saving}
              onClick={() => {
                const element = canvas.current;
                if (element)
                  element
                    .getContext("2d")
                    ?.clearRect(0, 0, element.width, element.height);
                setSigned(false);
              }}
            >
              {t("Clear")}
            </Button>
          </div>
          <canvas
            ref={canvas}
            width={800}
            height={200}
            aria-labelledby="pod-signature-label"
            className="block h-32 w-full touch-none rounded-lg border border-line bg-white"
            onPointerDown={draw}
            onPointerMove={draw}
            onPointerUp={stop}
            onPointerCancel={stop}
            onLostPointerCapture={stop}
          />
          {error && (
            <Alert severity="error" sx={{ mt: 2 }}>
              <ProviderMessage message={error} />
            </Alert>
          )}
        </DialogContent>
        <DialogActions>
          <Button type="button" disabled={saving} onClick={onClose}>
            {t("Cancel")}
          </Button>
          <Button
            type="submit"
            variant="contained"
            disabled={saving || !signed}
          >
            {saving ? t("Saving…") : t("Finish delivery and save POD")}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}
