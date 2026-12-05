"use client";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";

import { useCallback, useEffect, useRef, useState, memo, useMemo } from "react";
import NextLink from "next/link";
import Badge from "@mui/material/Badge";
import IconButton from "@mui/material/IconButton";
import Popover from "@mui/material/Popover";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import Button from "@mui/material/Button";
import List from "@mui/material/List";
import ListItem from "@mui/material/ListItem";
import Link from "@mui/material/Link";
import Alert from "@mui/material/Alert";
import { Bell, Check } from "lucide-react";
import { apiFetch } from "@/lib/api";
import {
  canShowNavigation,
  type NavigationAccess,
} from "@/lib/navigation-access";
import { EmptyState } from "@/components/empty-state";
import { ContentSkeleton } from "@/components/content-skeleton";

type Notification = {
  id: string;
  read_at: string | null;
  created_at: string;
  payload: { title?: string; body?: string; link?: string };
};

interface NotificationBellInnerProps {
  access: NavigationAccess | null;
}

function NotificationBellInner({ access }: NotificationBellInnerProps) {
  const { t } = useLanguage();
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const [rows, setRows] = useState<Notification[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const fetching = useRef(false);
  const enabled = canShowNavigation("/notifications", access);

  const refresh = useCallback(async () => {
    if (!enabled || fetching.current) return;
    fetching.current = true;
    try {
      const response = await apiFetch("/notifications");
      if (!response.ok) throw new Error("Notifications could not load.");
      const data = await response.json();
      setRows(Array.isArray(data) ? data : data.results || []);
      setError("");
    } catch {
      setError("Notifications could not load. Retry to see current alerts.");
    } finally {
      fetching.current = false;
      setLoading(false);
    }
  }, [enabled]);

  useEffect(() => {
    if (!enabled) {
      setRows([]);
      return;
    }
    void refresh();
    const update = () => {
      if (!document.hidden) void refresh();
    };
    const timer = window.setInterval(update, 30000);
    window.addEventListener("focus", update);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", update);
    };
  }, [enabled, refresh]);

  const visible = useMemo(
    () =>
      enabled
        ? rows.filter((row) => {
            const href = row.payload.link || "/notifications";
            return (
              href.startsWith("/") &&
              !href.startsWith("//") &&
              canShowNavigation(href.split(/[?#]/)[0], access)
            );
          })
        : [],
    [enabled, rows, access],
  );

  const unread = useMemo(
    () => visible.filter((row) => !row.read_at).length,
    [visible],
  );

  if (!enabled) return null;

  async function read(id: string) {
    setBusy(id);
    try {
      const response = await apiFetch(`/notifications/${id}/read`, {
        method: "PATCH",
      });
      if (!response.ok) throw new Error();
      const result = await response.json();
      setRows((current) =>
        current.map((row) =>
          row.id === id ? { ...row, read_at: result.read_at } : row,
        ),
      );
    } catch {
      setError("Could not mark this notification as read. Please retry.");
    } finally {
      setBusy("");
    }
  }

  const bellButton = (
    <IconButton
      aria-label={
        error
          ? t("Notifications unavailable")
          : t("Notifications, {value1} unread", { value1: String(unread) })
      }
      aria-haspopup="dialog"
      aria-expanded={Boolean(anchor)}
      aria-controls={anchor ? "notification-preview" : undefined}
      onClick={(event) => {
        setAnchor(event.currentTarget);
        void refresh();
      }}
      sx={{
        width: 44,
        height: 44,
        borderRadius: 1.5,
        border: "1px solid #DDE5DC",
        color: "#234A37",
        bgcolor: "#F6F8F1",
        '&:hover, &[aria-expanded="true"]': {
          bgcolor: "#E2F0E5",
          borderColor: "#C7DFCD",
        },
      }}
    >
      <Badge
        badgeContent={error ? "!" : unread}
        color={error ? "warning" : "error"}
        max={99}
        sx={{
          "& .MuiBadge-badge": {
            border: "2px solid #F6F8F1",
            fontWeight: 700,
            fontSize: ".6875rem",
            fontFamily: "var(--font-mono)",
          },
        }}
      >
        <Bell size={19} aria-hidden />
      </Badge>
    </IconButton>
  );

  const popoverContent = (
    <>
      <Stack
        direction="row"
        sx={{ justifyContent: "space-between", alignItems: "center" }}
      >
        <Typography variant="h6" sx={{ fontFamily: "var(--font-display)" }}>
          {t("Notifications")}
        </Typography>
        <Button onClick={() => void refresh()}>{t("Refresh")}</Button>
      </Stack>
      {error && (
        <Alert severity="error">
          <ProviderMessage message={error} />
        </Alert>
      )}
      {loading ? (
        <ContentSkeleton
          variant="cards"
          rows={2}
          label={t("Loading notifications")}
        />
      ) : !visible.length ? (
        <EmptyState
          title={t("No notifications yet")}
          description={t("Your workspace alerts will appear here.")}
        />
      ) : (
        <List disablePadding>
          {visible.slice(0, 8).map((row) => (
            <ListItem
              key={row.id}
              disableGutters
              sx={{
                borderBottom: "1px solid",
                borderColor: "divider",
                alignItems: "flex-start",
                gap: 1,
                py: 1.5,
              }}
            >
              <Stack spacing={0.5} sx={{ flex: 1, minWidth: 0 }}>
                <Link
                  component={NextLink}
                  href={row.payload.link || "/notifications"}
                  onClick={() => setAnchor(null)}
                  sx={{
                    fontWeight: row.read_at ? 400 : 700,
                    fontFamily: "var(--font-sans)",
                  }}
                >
                  {row.payload.title || t("Workspace update")}
                </Link>
                <Typography
                  variant="body2"
                  color="text.secondary"
                  sx={{ fontFamily: "var(--font-sans)" }}
                >
                  {row.payload.body}
                </Typography>
                <Typography
                  variant="caption"
                  color="text.secondary"
                  sx={{ fontFamily: "var(--font-sans)" }}
                >
                  {new Date(row.created_at).toLocaleString()}
                </Typography>
              </Stack>
              {!row.read_at && (
                <IconButton
                  size="small"
                  disabled={Boolean(busy)}
                  aria-label={t("Mark {value1} as read", {
                    value1: String(row.payload.title || "notification"),
                  })}
                  onClick={() => void read(row.id)}
                >
                  <Check size={17} />
                </IconButton>
              )}
            </ListItem>
          ))}
        </List>
      )}
      <Button
        fullWidth
        component={NextLink}
        href="/notifications"
        onClick={() => setAnchor(null)}
        sx={{ mt: 1 }}
      >
        {t("View all notifications")}
      </Button>
    </>
  );

  return (
    <>
      {bellButton}
      <Popover
        id="notification-preview"
        open={Boolean(anchor)}
        anchorEl={anchor}
        onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "right" }}
        transformOrigin={{ vertical: "top", horizontal: "right" }}
        slotProps={{
          paper: {
            role: "dialog",
            "aria-label": "Notifications",
            sx: {
              width: 400,
              maxWidth: "calc(100vw - 24px)",
              maxHeight: "75vh",
              p: 2,
              mt: 1,
              border: "1px solid var(--brand-border)",
              borderRadius: 2,
              boxShadow: "0 12px 32px rgba(31, 61, 43, .12)",
            },
          },
        }}
      >
        {popoverContent}
      </Popover>
    </>
  );
}

const NotificationBellInnerMemo = memo(NotificationBellInner);

export function NotificationBell({
  access,
}: {
  access: NavigationAccess | null;
}) {
  return <NotificationBellInnerMemo access={access} />;
}
