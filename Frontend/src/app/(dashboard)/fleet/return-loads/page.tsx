"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import { EmptyState } from "@/components/empty-state";
import { ContentSkeleton } from "@/components/content-skeleton";
import { WorkflowFeedback } from "@/components/workflow-feedback";
import { AppLink } from "@/components/product-ui";
import { apiFetch } from "@/lib/api";
import {
  ArrowRight,
  ChevronDown,
  CircleAlert,
  Clock3,
  MapPin,
  RefreshCw,
  Route,
  Truck,
  Wallet,
} from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import styles from "./return-loads.module.css";

type Suggestion = {
  id: string;
  source_trip: {
    id: string;
    trip_number: string;
    delivered_at: string;
    destination: string;
    vehicle: string;
    capacity: string | null;
    driver: string;
  };
  order: {
    id: string;
    order_number: string;
    customer: string;
    origin: string;
    destination: string;
    pickup_due_at: string | null;
    load_quantity: string | null;
    load_unit: string;
    agreed_amount: string | null;
  };
  match_reason: string;
  location_match_score: number;
  availability_gap_minutes: number | null;
  historical_lane: {
    sample_count: number;
    median_travel_minutes: number | null;
    estimated_arrival_at: string | null;
  };
  profitability: {
    status: "ESTIMATED" | "INSUFFICIENT_HISTORY";
    sample_count: number;
    historical_cost_per_km: string | null;
    historical_distance_km: string | null;
    estimated_cost: string | null;
    estimated_profit: string | null;
    estimated_margin_percent: string | null;
    basis: string;
  };
  warnings: string[];
  offer: {
    id: string;
    status: "OFFERED" | "DECLINED" | "BOOKED";
    proposed_amount: string;
    notes: string;
    booked_trip_id: string | null;
  } | null;
};

const currency = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
});
const dateTime = new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium",
  timeStyle: "short",
});

const offerStatuses = {
  SUGGESTED: { label: "Suggested", tone: styles.suggested },
  OFFERED: { label: "Awaiting customer", tone: styles.caution },
  DECLINED: { label: "Declined", tone: styles.neutral },
  BOOKED: { label: "Booked", tone: styles.positive },
};

export default function ReturnLoadsPage() {
  const { t } = useLanguage();
  const [rows, setRows] = useState<Suggestion[]>([]);
  const [feedback, setFeedback] = useState<{
    message: string;
    severity: "success" | "error";
  }>();
  const [loadError, setLoadError] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [actingOn, setActingOn] = useState("");

  const load = useCallback(async () => {
    setBusy(true);
    try {
      const response = await apiFetch("/fleet/return-loads");
      const payload = await response.json();
      if (!response.ok)
        throw new Error(
          payload.error ||
            payload.detail ||
            "Could not load return-load suggestions.",
        );
      setRows(payload.suggestions || []);
      setLoaded(true);
      setLoadError("");
    } catch (error) {
      setLoadError(
        error instanceof Error
          ? error.message
          : "Could not load return-load suggestions.",
      );
    } finally {
      setBusy(false);
      setLoading(false);
    }
  }, []);

  async function recordOffer(
    event: FormEvent<HTMLFormElement>,
    item: Suggestion,
  ) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setFeedback(undefined);
    setActingOn(`${item.id}:offer`);
    try {
      const response = await apiFetch(
        `/fleet/return-loads/${item.source_trip.id}/${item.order.id}/offer`,
        {
          method: "POST",
          body: JSON.stringify({
            proposed_amount: form.get("amount"),
            notes: form.get("notes"),
          }),
        },
      );
      const result = await response.json();
      if (!response.ok)
        throw new Error(result.error || "Could not record the customer offer.");
      await load();
      setFeedback({
        message:
          "Offer recorded. Contact the customer through your usual channel.",
        severity: "success",
      });
    } catch (error) {
      setFeedback({
        message:
          error instanceof Error
            ? error.message
            : "Could not record the offer.",
        severity: "error",
      });
    } finally {
      setActingOn("");
    }
  }

  async function offerAction(
    item: Suggestion,
    action: "confirm" | "decline",
    formElement?: HTMLFormElement,
  ) {
    const form = formElement ? new FormData(formElement) : null;
    setFeedback(undefined);
    setActingOn(`${item.id}:${action}`);
    try {
      const body =
        action === "confirm"
          ? {
              customer_accepted: form?.get("customer_accepted") === "on",
              suitability_confirmed:
                form?.get("suitability_confirmed") === "on",
              accepted_amount: form?.get("accepted_amount"),
              notes: form?.get("notes"),
            }
          : { notes: form?.get("notes") };
      const response = await apiFetch(
        `/fleet/return-loads/${item.source_trip.id}/${item.order.id}/${action}`,
        {
          method: "POST",
          body: JSON.stringify(body),
        },
      );
      const result = await response.json();
      if (!response.ok)
        throw new Error(
          result.error || "Could not update this return-load offer.",
        );
      await load();
      setFeedback({
        message:
          action === "confirm"
            ? `Customer acceptance recorded. ${result.trip_number} is assigned and ready for dispatch.`
            : "Offer marked as declined.",
        severity: "success",
      });
    } catch (error) {
      setFeedback({
        message:
          error instanceof Error
            ? error.message
            : "Could not update the offer.",
        severity: "error",
      });
    } finally {
      setActingOn("");
    }
  }

  useEffect(() => {
    void load();
  }, [load]);

  const metrics = [
    { label: "Possible matches", value: rows.length, icon: Route },
    {
      label: "Awaiting customer",
      value: rows.filter((item) => item.offer?.status === "OFFERED").length,
      icon: Clock3,
    },
    {
      label: "Matches with warnings",
      value: rows.filter((item) => item.warnings.length > 0).length,
      icon: CircleAlert,
    },
  ];

  return (
    <main className={styles.page}>
      <header className={styles.hero}>
        <div>
          <h1>{t("Return Loads")}</h1>
          <p>
            {t(
              "Match open transport orders with trucks near their last delivery stop.",
            )}
          </p>
        </div>
        <div className={styles.actions}>
          <AppLink href="/fleet/orders" className={styles.heroLink}>
            {t("Transport orders ")}
            <ArrowRight size={15} aria-hidden />
          </AppLink>
          <button
            type="button"
            className={styles.heroButton}
            onClick={() => void load()}
            disabled={loading || busy || Boolean(actingOn)}
          >
            <RefreshCw size={15} aria-hidden />
            {busy ? t("Refreshing…") : t("Refresh matches")}
          </button>
        </div>
      </header>

      <dl className={styles.metrics} aria-label={t("Return load summary")}>
        {metrics.map(({ label, value, icon: Icon }) => (
          <div key={label} className={styles.metric}>
            <span className={styles.iconTile}>
              <Icon size={18} aria-hidden />
            </span>
            <div>
              <dt>{label}</dt>
              <dd>{loaded ? value : "—"}</dd>
            </div>
          </div>
        ))}
      </dl>

      {loadError && <WorkflowFeedback message={loadError} severity="error" />}
      {feedback && <WorkflowFeedback {...feedback} />}

      <section
        aria-labelledby="return-load-matches"
        aria-busy={loading || busy}
        className={styles.matches}
      >
        <header className={styles.sectionHeader}>
          <h2 id="return-load-matches">{t("Suggested matches")}</h2>
          <p>
            {t(
              "Review the route, load, truck capacity, and driver hours before assigning.",
            )}
          </p>
        </header>
        {loading ? (
          <ContentSkeleton
            variant="table"
            rows={4}
            label={t("Finding possible return loads")}
          />
        ) : (
          loaded &&
          (rows.length > 0 ? (
            rows.map((item) => (
              <ReturnLoadCard
                key={item.id}
                item={item}
                actingOn={actingOn}
                busy={busy}
                onOffer={recordOffer}
                onAction={offerAction}
              />
            ))
          ) : (
            <div className={styles.card}>
              <EmptyState
                title={t("No return loads found")}
                description={t(
                  "Matches appear when an open transport order has a pickup near a truck’s last delivery stop.",
                )}
              />
            </div>
          ))
        )}
      </section>
    </main>
  );
}

function ReturnLoadCard({
  item,
  busy,
  actingOn,
  onOffer,
  onAction,
}: {
  item: Suggestion;
  busy: boolean;
  actingOn: string;
  onOffer: (
    event: FormEvent<HTMLFormElement>,
    item: Suggestion,
  ) => Promise<void>;
  onAction: (
    item: Suggestion,
    action: "confirm" | "decline",
    form?: HTMLFormElement,
  ) => Promise<void>;
}) {
  const { t } = useLanguage();
  const { order, source_trip: trip, profitability, offer } = item;
  const status = offerStatuses[offer?.status ?? "SUGGESTED"];
  const disabled = busy || Boolean(actingOn);
  const pickup = order.pickup_due_at
    ? dateTime.format(new Date(order.pickup_due_at))
    : "Not scheduled";

  return (
    <article className={styles.card}>
      <header className={styles.cardHeader}>
        <div className={styles.identity}>
          <span className={styles.iconTile}>
            <Route size={18} aria-hidden />
          </span>
          <div>
            <h3>{order.order_number}</h3>
            <p>{order.customer}</p>
          </div>
        </div>
        <div className={styles.tags}>
          <span className={`${styles.tag} ${styles.suggested}`}>
            {Math.round(item.location_match_score * 100)}
            {t("% location match")}
          </span>
          <span className={`${styles.tag} ${status.tone}`}>{status.label}</span>
        </div>
      </header>

      <div className={styles.details}>
        <section className={styles.detail}>
          <h4>
            <Truck size={16} aria-hidden />
            {t(" Truck’s last stop")}
          </h4>
          <p className={styles.place}>{trip.destination}</p>
          <p className={styles.meta}>
            {trip.vehicle} · {trip.driver}
          </p>
          <p className={styles.meta}>
            {t("Trip ")}
            {trip.trip_number}
            {t(" · Delivered ")}
            {dateTime.format(new Date(trip.delivered_at))}
          </p>
        </section>
        <section className={styles.detail}>
          <h4>
            <MapPin size={16} aria-hidden />
            {t(" Return route")}
          </h4>
          <p className={styles.route}>
            <span>{order.origin}</span>
            <ArrowRight size={15} role="img" aria-label="to" />
            <span>{order.destination}</span>
          </p>
          <p className={styles.meta}>
            {order.load_quantity
              ? `${order.load_quantity} ${order.load_unit}`
              : t("Load size pending")}
          </p>
          <p className={styles.schedule}>
            <span>{t("Pickup")}</span>
            <span
              className={`${styles.tag} ${order.pickup_due_at ? styles.positive : styles.caution}`}
            >
              {pickup}
            </span>
          </p>
          {item.availability_gap_minutes !== null && (
            <p className={styles.meta}>
              {Number((item.availability_gap_minutes / 60).toFixed(1))}
              {t(" hr between delivery and pickup")}
            </p>
          )}
          {item.historical_lane.median_travel_minutes !== null && (
            <p className={styles.meta}>
              {t("Typical travel time · ")}
              {Number(
                (item.historical_lane.median_travel_minutes / 60).toFixed(1),
              )}
              {t(" hr")}
            </p>
          )}
        </section>
        <section className={`${styles.detail} ${styles.financial}`}>
          <h4>
            <Wallet size={16} aria-hidden />
            {t(" Freight & profitability")}
          </h4>
          <dl className={styles.money}>
            <div>
              <dt>{t("Agreed freight")}</dt>
              <dd>
                {order.agreed_amount === null
                  ? t("Pending")
                  : currency.format(Number(order.agreed_amount))}
              </dd>
            </div>
            {profitability.status === "ESTIMATED" && (
              <>
                <div>
                  <dt>{t("Estimated cost")}</dt>
                  <dd>
                    {profitability.estimated_cost === null
                      ? "—"
                      : currency.format(Number(profitability.estimated_cost))}
                  </dd>
                </div>
                {profitability.estimated_profit !== null && (
                  <div>
                    <dt>{t("Estimated profit")}</dt>
                    <dd
                      className={
                        Number(profitability.estimated_profit) < 0
                          ? styles.loss
                          : styles.profit
                      }
                    >
                      {currency.format(Number(profitability.estimated_profit))}
                    </dd>
                  </div>
                )}
              </>
            )}
          </dl>
          {profitability.status === "ESTIMATED" ? (
            <p className={styles.meta}>
              {profitability.estimated_margin_percent !== null &&
                t("{value1}% margin · ", {
                  value1: String(profitability.estimated_margin_percent),
                })}
              {t("Based on ")}
              {profitability.sample_count}
              {t(" similar trips")}
            </p>
          ) : (
            <p className={styles.meta}>
              {t("More trip history is needed for a cost estimate.")}
            </p>
          )}
          <details className={styles.estimate}>
            <summary>{t("Estimate basis")}</summary>
            <p>{profitability.basis}</p>
          </details>
        </section>
      </div>

      {item.warnings.length > 0 && (
        <aside className={styles.warnings}>
          <h4>
            <CircleAlert size={16} aria-hidden />
            {t(" Check before assigning")}
          </h4>
          <ul>
            {item.warnings.map((warning) => (
              <li key={warning}>
                <ProviderMessage message={warning} />
              </li>
            ))}
          </ul>
        </aside>
      )}

      {offer?.status === "BOOKED" ? (
        <div className={styles.booked}>
          <p>{t("Customer accepted. The truck and driver are assigned.")}</p>
          <AppLink href="/fleet/dispatch" className={styles.primaryButton}>
            {t("Open dispatch ")}
            <ArrowRight size={15} aria-hidden />
          </AppLink>
        </div>
      ) : (
        <div className={styles.offerArea}>
          <details className={styles.offerPanel}>
            <summary>
              {offer?.status === "OFFERED"
                ? t("Change customer offer")
                : t("Make an offer")}
              <ChevronDown size={17} aria-hidden />
            </summary>
            <form
              onSubmit={(event) => void onOffer(event, item)}
              className={styles.form}
            >
              <p className={styles.meta}>
                {t(
                  "KriyoPay records the offer. Contact the customer through your usual channel.",
                )}
              </p>
              <label>
                {t("Offer amount (₹)")}
                <input
                  name="amount"
                  required
                  type="number"
                  min="0.01"
                  step="0.01"
                  defaultValue={
                    offer?.proposed_amount || order.agreed_amount || ""
                  }
                />
              </label>
              <label>
                {t("Offer notes")}
                <input
                  name="notes"
                  maxLength={500}
                  defaultValue={offer?.notes || ""}
                  placeholder={t("Optional note")}
                />
              </label>
              <button
                type="submit"
                disabled={disabled}
                className={styles.primaryButton}
              >
                {actingOn === `${item.id}:offer`
                  ? t("Saving…")
                  : t("Save offer")}
              </button>
            </form>
          </details>
          {offer?.status === "OFFERED" && (
            <details className={styles.offerPanel}>
              <summary>
                {t("Record customer response")}
                <ChevronDown size={17} aria-hidden />
              </summary>
              <form
                onSubmit={(event) => {
                  event.preventDefault();
                  void onAction(item, "confirm", event.currentTarget);
                }}
                className={styles.form}
              >
                <label>
                  {t("Accepted amount (₹)")}
                  <input
                    name="accepted_amount"
                    required
                    type="number"
                    min="0.01"
                    step="0.01"
                    defaultValue={offer.proposed_amount}
                  />
                </label>
                <label>
                  {t("Acceptance notes")}
                  <input
                    name="notes"
                    maxLength={500}
                    placeholder={t("Optional note")}
                  />
                </label>
                <label className={styles.check}>
                  <input name="customer_accepted" type="checkbox" required />
                  {t("Customer agreed to this amount.")}
                </label>
                <label className={styles.check}>
                  <input
                    name="suitability_confirmed"
                    type="checkbox"
                    required
                  />
                  {t(
                    "I checked the truck, load size, route rules, and driver hours.",
                  )}
                </label>
                <div className={styles.actions}>
                  <button
                    type="submit"
                    disabled={disabled}
                    className={styles.primaryButton}
                  >
                    {actingOn === `${item.id}:confirm`
                      ? t("Booking…")
                      : t("Confirm and assign")}
                  </button>
                  <button
                    type="button"
                    disabled={disabled}
                    onClick={() => void onAction(item, "decline")}
                    className={styles.secondaryButton}
                  >
                    {actingOn === `${item.id}:decline`
                      ? t("Saving…")
                      : t("Mark declined")}
                  </button>
                </div>
              </form>
            </details>
          )}
        </div>
      )}
    </article>
  );
}
