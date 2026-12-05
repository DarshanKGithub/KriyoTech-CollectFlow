"use client";
import { useLanguage } from "@/components/language-provider";

import { useEffect, useRef, useState, useCallback, memo } from "react";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Chip from "@mui/material/Chip";
import CircularProgress from "@mui/material/CircularProgress";
import { Pause, Play, RefreshCw } from "lucide-react";
import { accessToken } from "@/lib/api";

/** Near-live polling for the active page; never submits forms or repeats writes. */
interface LiveDataProps {
  onRefresh: () => Promise<unknown>;
  interval?: number;
  paused?: boolean;
  compact?: boolean;
}

function LiveDataInner({
  onRefresh,
  interval = 15000,
  paused = false,
  compact = false,
}: LiveDataProps) {
  const { t } = useLanguage();
  const callback = useRef(onRefresh);
  callback.current = onRefresh;
  const pauseRef = useRef(paused);
  pauseRef.current = paused;
  const refreshRef = useRef<() => void>(() => {});
  const [userPaused, setUserPaused] = useState(false);
  const userPauseRef = useRef(false);
  const [environment, setEnvironment] = useState<
    "ready" | "offline" | "hidden" | "editing"
  >("ready");
  const [refreshing, setRefreshing] = useState(false);
  const [updatedAt, setUpdatedAt] = useState("");
  const [failed, setFailed] = useState(false);

  const failuresRef = useRef(0);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const activeRef = useRef(false);
  const runningRef = useRef(false);

  const state = useCallback(() => {
    if (!navigator.onLine) return "offline";
    if (document.hidden) return "hidden";
    if (document.activeElement?.closest("form")) return "editing";
    return "ready";
  }, []);

  const scheduleNextRef = useRef<() => void>(() => {});

  const runRefresh = useCallback(async () => {
    if (!activeRef.current || runningRef.current) return;
    const current = state();
    setEnvironment(current);
    if (
      userPauseRef.current ||
      pauseRef.current ||
      current !== "ready" ||
      !accessToken()
    ) {
      scheduleNextRef.current();
      return;
    }
    runningRef.current = true;
    if (timerRef.current) clearTimeout(timerRef.current);
    setRefreshing(true);
    try {
      await callback.current();
      if (activeRef.current) {
        failuresRef.current = 0;
        setFailed(false);
        setUpdatedAt(
          new Date().toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
          }),
        );
      }
    } catch {
      if (activeRef.current) {
        failuresRef.current = Math.min(failuresRef.current + 1, 3);
        setFailed(true);
      }
    } finally {
      runningRef.current = false;
      if (activeRef.current) {
        setRefreshing(false);
        scheduleNextRef.current();
      }
    }
  }, [state]);

  const scheduleNext = useCallback(() => {
    if (timerRef.current) clearTimeout(timerRef.current);
    if (activeRef.current)
      timerRef.current = setTimeout(
        () => {
          void runRefresh();
        },
        Math.min(interval * 2 ** failuresRef.current, 120000),
      );
  }, [interval, runRefresh]);

  useEffect(() => {
    scheduleNextRef.current = scheduleNext;
  }, [scheduleNext]);

  const syncEnvironment = useCallback(() => {
    setEnvironment(state());
  }, [state]);

  const resume = useCallback(() => {
    syncEnvironment();
    void runRefresh();
  }, [syncEnvironment, runRefresh]);

  useEffect(() => {
    activeRef.current = true;
    failuresRef.current = 0;
    syncEnvironment();
    scheduleNextRef.current();
    document.addEventListener("visibilitychange", resume);
    document.addEventListener("focusin", syncEnvironment);
    document.addEventListener("focusout", syncEnvironment);
    window.addEventListener("online", resume);
    window.addEventListener("offline", syncEnvironment);
    window.addEventListener("focus", resume);
    return () => {
      activeRef.current = false;
      if (timerRef.current) clearTimeout(timerRef.current);
      document.removeEventListener("visibilitychange", resume);
      document.removeEventListener("focusin", syncEnvironment);
      document.removeEventListener("focusout", syncEnvironment);
      window.removeEventListener("online", resume);
      window.removeEventListener("offline", syncEnvironment);
      window.removeEventListener("focus", resume);
    };
  }, [interval, syncEnvironment, resume]);

  refreshRef.current = () => {
    void runRefresh();
  };

  const stopped = userPaused || paused || environment !== "ready";
  const label =
    environment === "offline"
      ? "Offline"
      : environment === "editing"
        ? "Paused while editing"
        : paused || userPaused || environment === "hidden"
          ? "Updates paused"
          : failed
            ? "Refresh failed"
            : refreshing
              ? "Updating…"
              : "Auto refresh";

  const compactView = (
    <div
      className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500"
      role="status"
      aria-live="polite"
    >
      <span>
        {failed
          ? t("Refresh failed · showing previous data")
          : environment === "offline"
            ? t("Offline · showing previous data")
            : refreshing
              ? t("Updating…")
              : stopped
                ? label
                : updatedAt
                  ? t("Updated {value1}", { value1: String(updatedAt) })
                  : t("Updates every {value1} seconds", {
                      value1: String(Math.round(interval / 1000)),
                    })}
      </span>
      <div className="flex gap-1">
        <Button
          size="small"
          onClick={() => {
            userPauseRef.current = !userPauseRef.current;
            setUserPaused(userPauseRef.current);
            if (!userPauseRef.current) refreshRef.current();
          }}
        >
          {userPaused ? t("Resume") : t("Pause")}
        </Button>
        <Button
          size="small"
          disabled={
            refreshing || paused || environment !== "ready" || userPaused
          }
          onClick={() => refreshRef.current()}
          startIcon={<RefreshCw size={13} />}
        >
          {t("Refresh")}
        </Button>
      </div>
    </div>
  );

  const fullView = (
    <div
      className="my-4 rounded-xl border border-line bg-white px-3 py-2"
      role="status"
      aria-live="polite"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-3">
          <Chip
            size="small"
            label={label}
            color={
              failed || environment === "offline"
                ? "warning"
                : stopped
                  ? "default"
                  : "success"
            }
            variant="outlined"
            icon={
              refreshing ? (
                <CircularProgress size={12} color="inherit" />
              ) : undefined
            }
          />
          <span className="text-xs text-slate-500">
            {updatedAt
              ? t("Last updated {value1} · ", { value1: String(updatedAt) })
              : ""}
            {failed
              ? t("Retrying with longer intervals")
              : t("Checks every {value1} seconds", {
                  value1: String(Math.round(interval / 1000)),
                })}
          </span>
        </div>
        <div className="flex gap-1">
          <Button
            size="small"
            onClick={() => {
              userPauseRef.current = !userPauseRef.current;
              setUserPaused(userPauseRef.current);
              if (!userPauseRef.current) refreshRef.current();
            }}
            startIcon={userPaused ? <Play size={13} /> : <Pause size={13} />}
          >
            {userPaused ? t("Resume") : t("Pause")}
          </Button>
          <Button
            size="small"
            disabled={
              refreshing || paused || environment !== "ready" || userPaused
            }
            onClick={() => refreshRef.current()}
            startIcon={<RefreshCw size={13} />}
          >
            {t("Refresh now")}
          </Button>
        </div>
      </div>
      {failed && (
        <Alert severity="warning" sx={{ mt: 1 }}>
          {t(
            "Could not refresh. Last loaded data is still shown. Updates will retry automatically.",
          )}
        </Alert>
      )}
    </div>
  );

  return compact ? compactView : fullView;
}

const LiveDataInnerMemo = memo(LiveDataInner);

export function LiveData(props: LiveDataProps) {
  return <LiveDataInnerMemo {...props} />;
}
