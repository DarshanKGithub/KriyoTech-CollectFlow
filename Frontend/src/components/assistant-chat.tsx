"use client";

import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Bot,
  ClipboardList,
  LockKeyhole,
  Plus,
  Route,
  Send,
  Truck,
  X,
} from "lucide-react";
import Link from "next/link";
import {
  useCallback,
  useContext,
  useEffect,
  useId,
  useRef,
  useState,
  type FormEvent,
} from "react";
import { ProviderMessage } from "@/components/provider-message";
import { useLanguage } from "@/components/language-provider";
import { Button } from "@/components/ui/button";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import { apiFetch } from "@/lib/api";
import { apiError } from "@/lib/finance";
import { cn } from "@/lib/utils";

type Source =
  | { title: string; restricted: true }
  | {
      title: string;
      restricted?: false;
      href: string;
      checked_at: string;
      search: string;
      statuses: string[];
      total: number;
      counts?: { status: string; total: number }[];
      rows: {
        reference: string;
        status: string;
        description: string;
        href?: string;
        times: { label: string; at: string }[];
      }[];
    };
type Turn = {
  question: string;
  answer: string;
  sources?: Source[];
  context?: string;
};
const topics = [
  {
    title: "Transport orders",
    prompt: "Which transport orders are in transit?",
    icon: ClipboardList,
    feature: "fleet_orders",
  },
  {
    title: "Trips",
    prompt: "Show trips in progress",
    icon: Route,
    feature: "fleet_trips",
  },
  {
    title: "Fleet availability",
    prompt: "Which trucks are available now?",
    icon: Truck,
    feature: "fleet_assets",
  },
];
const helpTopic = {
  title: "KriyoPay help",
  prompt: "How do I create a quotation from a lead?",
  icon: BookOpen,
};
const statusTones: Record<string, string> = {
  Available: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  Delivered: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  Completed: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  "In transit": "bg-sky-50 text-sky-900 ring-sky-200",
  "In progress": "bg-sky-50 text-sky-900 ring-sky-200",
  "In maintenance": "bg-amber-50 text-amber-900 ring-amber-200",
  Cancelled: "bg-rose-50 text-rose-800 ring-rose-200",
};
const displayTime = (value: string) =>
  new Date(value).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });

export function ChatbotUnavailable() {
  const { t } = useLanguage();
  return (
    <section
      className="flex items-start gap-3 rounded-2xl border border-[#d7e5df] bg-[#f4f8f5] p-5"
      aria-label={t("Chatbot availability")}
    >
      <LockKeyhole
        size={19}
        aria-hidden="true"
        className="mt-0.5 shrink-0 text-[#306b55]"
      />
      <div>
        <p className="font-semibold text-[#17382e]">
          {t("Chatbot is disabled for this workspace")}
        </p>
        <p className="mt-1 text-sm leading-relaxed text-muted-foreground">
          {t(
            "Ask your administrator to enable AI Operations Copilot & Chatbot under Feature access for this company.",
          )}
        </p>
      </div>
    </section>
  );
}

function WorkspaceSource({
  source,
  onNavigate,
}: {
  source: Source;
  onNavigate?: () => void;
}) {
  const { t } = useLanguage();
  const Icon =
    topics.find((topic) => topic.title === source.title)?.icon ?? ClipboardList;
  return (
    <section
      aria-label={t(source.title)}
      className="min-w-0 overflow-hidden rounded-2xl border border-[#dbe6e0] bg-white text-sm shadow-sm"
    >
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-[#e5ede8] bg-[#f3f8f5] px-3 py-3 sm:px-4">
        <h2 className="flex min-w-0 items-center gap-2 font-semibold text-[#18392e]">
          <Icon
            size={17}
            aria-hidden="true"
            className="shrink-0 text-[#34765c]"
          />
          {t(source.title)}
        </h2>
        {!source.restricted && (
          <span className="rounded-full bg-white px-2 py-0.5 text-xs font-medium tabular-nums text-[#356951] ring-1 ring-[#dbe6e0]">
            {source.total} {t(source.total === 1 ? "match" : "matches")}
          </span>
        )}
      </header>
      {source.restricted ? (
        <p className="px-3 py-4 text-muted-foreground sm:px-4">
          {t("This workspace does not have access to this data.")}
        </p>
      ) : (
        <>
          {(source.search || source.statuses.length > 0) && (
            <p className="border-b border-[#eef2ef] px-3 py-2 text-xs text-muted-foreground [overflow-wrap:anywhere] sm:px-4">
              {t("Filters")} ·{" "}
              {[source.search, ...source.statuses.map((value) => t(value))]
                .filter(Boolean)
                .join(" · ")}
            </p>
          )}
          {source.counts && (
            <ul className="flex flex-wrap gap-2 px-3 py-3 text-xs sm:px-4">
              {source.counts.map((count) => (
                <li
                  key={count.status}
                  className="rounded-lg bg-[#edf4ef] px-2.5 py-1.5 text-[#315946]"
                >
                  <strong>{count.total}</strong> {t(count.status)}
                </li>
              ))}
            </ul>
          )}
          {source.rows.length ? (
            <ul className="divide-y divide-[#eef2ef]">
              {source.rows.map((row) => (
                <li
                  key={row.reference}
                  className="space-y-1 px-3 py-3 [overflow-wrap:anywhere] sm:px-4"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    {row.href ? (
                      <Link
                        className="font-semibold text-[#24664d] underline decoration-[#8eb9a5] underline-offset-4 hover:decoration-current"
                        href={row.href}
                        onClick={onNavigate}
                      >
                        {row.reference}
                      </Link>
                    ) : (
                      <strong className="text-[#18392e]">
                        {row.reference}
                      </strong>
                    )}
                    <span
                      className={cn(
                        "rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset",
                        statusTones[row.status] ??
                          "bg-slate-50 text-slate-700 ring-slate-200",
                      )}
                    >
                      {t(row.status)}
                    </span>
                  </div>
                  {row.description && (
                    <p className="text-muted-foreground">{row.description}</p>
                  )}
                  {row.times.length > 0 && (
                    <ul className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground">
                      {row.times.map((item) => (
                        <li key={item.label}>
                          {t(item.label)} ·{" "}
                          <time dateTime={item.at}>{displayTime(item.at)}</time>
                        </li>
                      ))}
                    </ul>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p className="px-3 py-4 text-muted-foreground sm:px-4">
              {t(
                "No matching records in your current workspace and branch scope.",
              )}
            </p>
          )}
          {source.total > source.rows.length && (
            <p className="px-3 pb-3 text-xs text-muted-foreground sm:px-4">
              {t("Showing the first {value} results.", {
                value: source.rows.length,
              })}
            </p>
          )}
          <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-[#e5ede8] px-3 py-2.5 sm:px-4">
            <p className="text-xs text-muted-foreground">
              {t("Checked")}{" "}
              <time dateTime={source.checked_at}>
                {displayTime(source.checked_at)}
              </time>
            </p>
            <Link
              href={source.href}
              onClick={onNavigate}
              className="inline-flex items-center gap-1 rounded text-xs font-semibold text-[#24664d] hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2"
            >
              {t("Open register")}
              <ArrowUpRight size={14} aria-hidden="true" />
            </Link>
          </footer>
        </>
      )}
    </section>
  );
}

function ChatMessage({
  content,
  author,
  user = false,
}: {
  content: string;
  author: string;
  user?: boolean;
}) {
  return (
    <div
      className={cn("flex min-w-0 items-start gap-2", user && "justify-end")}
    >
      {!user && (
        <div className="grid size-8 shrink-0 place-items-center rounded-xl bg-[#dcece2] text-[#24664d]">
          <Bot size={17} aria-hidden="true" />
        </div>
      )}
      <div
        className={cn(
          "min-w-0 rounded-2xl px-3 py-2.5 sm:px-4 sm:py-3",
          user
            ? "max-w-[90%] rounded-tr-sm bg-[#214638] text-white"
            : "max-w-[calc(100%-2.5rem)] rounded-tl-sm border border-[#dbe6e0] bg-white text-[#19332b] shadow-sm",
        )}
      >
        <p
          className={cn(
            "mb-1 text-xs font-semibold",
            user ? "text-[#d9ede1]" : "text-[#376c56]",
          )}
        >
          {author}
        </p>
        <p className="whitespace-pre-wrap text-sm leading-relaxed [overflow-wrap:anywhere]">
          {content}
        </p>
      </div>
    </div>
  );
}

type AssistantChatProps = {
  compact?: boolean;
  open?: boolean;
  titleId?: string;
  onClose?: () => void;
  onNavigate?: () => void;
};

export function AssistantChat({
  compact = false,
  open = true,
  titleId,
  onClose,
  onNavigate,
}: AssistantChatProps) {
  const { t } = useLanguage();
  const access = useContext(WorkspaceAccessContext);
  const liveTopics = topics.filter(
    (topic) => access?.entitlements?.features?.[topic.feature]?.enabled,
  );
  const starterTopics =
    liveTopics.length < topics.length ? [...liveTopics, helpTopic] : liveTopics;
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const request = useRef<AbortController | null>(null);
  const transcript = useRef<HTMLDivElement>(null);
  const lastTurn = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const messageId = useId();

  useEffect(() => () => request.current?.abort(), []);
  useEffect(() => {
    if (!open || !transcript.current) return;
    if (!turns.length && !pending) {
      transcript.current.scrollTop = 0;
      return;
    }
    transcript.current.scrollTop =
      !pending && turns.at(-1)?.sources && lastTurn.current
        ? lastTurn.current.offsetTop
        : transcript.current.scrollHeight;
  }, [turns, pending, error, open]);

  const clearChat = useCallback(() => {
    request.current?.abort();
    request.current = null;
    setTurns([]);
    setDraft("");
    setPending("");
    setBusy(false);
    setError("");
  }, []);

  useEffect(() => {
    window.addEventListener("kriyopay:branch-change", clearChat);
    return () =>
      window.removeEventListener("kriyopay:branch-change", clearChat);
  }, [clearChat]);

  async function send(message: string) {
    const question = message.trim();
    if (!question || request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setError("");
    setPending(question);
    const messages = turns.slice(-3).flatMap((turn) => [
      { role: "user", content: turn.question },
      {
        role: "assistant",
        content: (turn.context ?? turn.answer).slice(0, 4000),
      },
    ]);
    messages.push({ role: "user", content: question });
    try {
      const response = await apiFetch("/fleet/ai/chat", {
        method: "POST",
        body: JSON.stringify({ messages }),
        signal: controller.signal,
      });
      const data = await response.json().catch(() => null);
      if (
        !response.ok ||
        typeof data?.answer !== "string" ||
        !data.answer.trim()
      ) {
        throw new Error(apiError(data, "Could not get a reply. Please retry."));
      }
      if (controller.signal.aborted) return;
      setTurns((current) => [
        ...current,
        {
          question,
          answer: data.answer,
          sources: data.sources,
          context: data.context,
        },
      ]);
      setPending("");
    } catch (failure) {
      if (!controller.signal.aborted)
        setError(
          failure instanceof Error
            ? failure.message
            : "Could not get a reply. Please retry.",
        );
    } finally {
      if (request.current === controller) {
        request.current = null;
        setBusy(false);
      }
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draft.trim() || request.current) return;
    void send(draft);
    setDraft("");
  }

  return (
    <div
      className={cn(
        "flex min-w-0 flex-col overflow-hidden bg-white text-[#19332b]",
        compact
          ? "min-h-0 flex-1"
          : "mx-auto h-[clamp(31rem,calc(100dvh_-_var(--workspace-navbar-height,60px)_-_2.5rem),60rem)] max-w-5xl rounded-2xl border border-[#dae7de] shadow-[0_16px_54px_-34px_#234c3a] sm:rounded-[1.75rem]",
      )}
    >
      <header
        className={cn(
          "flex shrink-0 flex-wrap items-center justify-between gap-2 bg-[#15372c] bg-[linear-gradient(110deg,#15372c_30%,#255342)] text-white",
          compact ? "px-3 py-2.5 sm:px-4" : "px-3 py-3 sm:px-6 sm:py-5",
        )}
      >
        <div className="flex min-w-0 flex-1 items-center gap-2.5 sm:gap-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-[#dceee1] text-[#245944] sm:size-11">
            <Bot aria-hidden="true" size={22} />
          </span>
          <div className="min-w-0">
            {compact ? (
              <h2
                id={titleId}
                className="font-display text-base leading-tight sm:text-lg"
              >
                {t("AI Assistant Chatbot")}
              </h2>
            ) : (
              <h1 className="font-display text-lg leading-tight sm:text-2xl">
                {t("AI Assistant Chatbot")}
              </h1>
            )}
            <p className="mt-0.5 text-xs text-[#d8eae0]">
              {t("Workspace questions and live lookups")}
            </p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <Button
            type="button"
            size="sm"
            variant="outline"
            aria-label={t("New chat")}
            title={t("New chat")}
            className="min-h-9 border-white/25 bg-transparent px-2 text-white hover:bg-white/15 hover:text-white sm:px-3"
            onClick={() => {
              clearChat();
              input.current?.focus();
            }}
            disabled={!turns.length && !pending && !draft}
          >
            <Plus aria-hidden="true" size={17} />
            <span className="hidden min-[400px]:inline">{t("New chat")}</span>
          </Button>
          {onClose && (
            <Button
              type="button"
              size="icon"
              variant="ghost"
              aria-label={t("Close chatbot")}
              onClick={onClose}
              className="text-white hover:bg-white/15 hover:text-white"
            >
              <X size={18} aria-hidden="true" />
            </Button>
          )}
        </div>
      </header>
      <section
        aria-label={t("Assistant chat")}
        className="flex min-h-0 flex-1 flex-col"
      >
        <div
          ref={transcript}
          role="log"
          aria-label={t("Conversation")}
          aria-live="polite"
          tabIndex={0}
          className={cn(
            "relative min-h-0 flex-1 overflow-y-auto overscroll-contain bg-[#f3f7f3] px-3 py-4 focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[#34765c]",
            !compact && "sm:px-6 sm:py-6",
          )}
        >
          {!turns.length && !pending && (
            <div
              className={cn(
                "mx-auto flex min-h-full max-w-3xl flex-col justify-center",
                compact ? "gap-4" : "gap-5 sm:gap-7",
              )}
            >
              <div className={cn("text-center", compact && "text-left")}>
                {!compact && (
                  <span className="mx-auto mb-3 grid size-12 place-items-center rounded-2xl border border-[#d2e6da] bg-[#e2f0e7] text-[#24664d]">
                    <Bot aria-hidden="true" size={27} />
                  </span>
                )}
                <p
                  className={cn(
                    "font-display font-semibold leading-tight text-[#193c30]",
                    compact ? "text-xl" : "text-2xl sm:text-4xl",
                  )}
                >
                  {t("What would you like to check?")}
                </p>
                <p className="mt-2 text-sm leading-relaxed text-[#527063]">
                  {t("Ask in your own words or start with an example.")}
                </p>
              </div>
              <div
                className={cn(
                  "grid min-w-0 gap-2.5",
                  !compact &&
                    "xl:grid-cols-[repeat(auto-fit,minmax(13rem,1fr))]",
                )}
              >
                {starterTopics.map(({ title, prompt, icon: Icon }) => (
                  <button
                    type="button"
                    key={title}
                    className={cn(
                      "group flex min-w-0 items-center gap-3 rounded-xl border border-[#d8e5dc] bg-white p-3 text-left shadow-sm transition hover:border-[#85b39d] hover:bg-[#fbfefb] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#34765c]",
                      !compact && "xl:min-h-28 xl:items-start",
                    )}
                    onClick={() => void send(t(prompt))}
                  >
                    <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-[#e6f2e9] text-[#28654e]">
                      <Icon size={18} aria-hidden="true" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-semibold text-[#1f4435]">
                        {t(title)}
                      </span>
                      <span className="mt-0.5 block text-xs leading-relaxed text-[#527063]">
                        {t(prompt)}
                      </span>
                    </span>
                    <ArrowRight
                      size={15}
                      aria-hidden="true"
                      className="shrink-0 text-[#337c5d] group-hover:translate-x-0.5 motion-safe:transition-transform"
                    />
                  </button>
                ))}
              </div>
            </div>
          )}
          <div className="mx-auto max-w-3xl space-y-5">
            {turns.map((turn, index) => (
              <div
                key={index}
                ref={index === turns.length - 1 ? lastTurn : undefined}
                className="space-y-3"
              >
                <ChatMessage content={turn.question} author={t("You")} user />
                {turn.sources?.length ? (
                  <div className="space-y-2.5">
                    {turn.sources.map((source, sourceIndex) => (
                      <WorkspaceSource
                        key={sourceIndex}
                        source={source}
                        onNavigate={onNavigate}
                      />
                    ))}
                  </div>
                ) : (
                  <ChatMessage
                    content={turn.answer}
                    author={t("KriyoPay Assistant")}
                  />
                )}
              </div>
            ))}
            {pending && (
              <ChatMessage content={pending} author={t("You")} user />
            )}
            {busy && (
              <p
                role="status"
                className="flex items-center gap-2 text-sm text-[#527063]"
              >
                <span
                  aria-hidden="true"
                  className="size-2 rounded-full bg-[#398269] motion-safe:animate-pulse"
                />
                {t("Waiting for a reply…")}
              </p>
            )}
            {error && (
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-200 bg-white p-3 text-sm">
                <p role="alert" className="text-destructive">
                  <ProviderMessage message={error} />
                </p>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void send(pending)}
                >
                  {t("Retry message")}
                </Button>
              </div>
            )}
          </div>
        </div>
        <form
          onSubmit={submit}
          className={cn(
            "shrink-0 border-t border-[#dbe6e0] bg-white p-3",
            !compact && "sm:px-6 sm:py-4",
          )}
        >
          <div className="mx-auto max-w-3xl">
            <label htmlFor={messageId} className="sr-only">
              {t("Message")}
            </label>
            <div className="flex items-end gap-2 rounded-xl border border-[#cdded3] bg-[#fbfdfa] p-1.5 focus-within:border-[#34765c] focus-within:ring-2 focus-within:ring-[#cbe4d6]">
              <textarea
                id={messageId}
                ref={input}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                maxLength={2000}
                rows={2}
                placeholder={t(
                  turns.length
                    ? "Ask a follow-up…"
                    : "Ask about your workspace…",
                )}
                onKeyDown={(event) => {
                  if (
                    event.key !== "Enter" ||
                    event.shiftKey ||
                    event.nativeEvent.isComposing ||
                    !window.matchMedia("(pointer: fine)").matches
                  )
                    return;
                  if (request.current) return;
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }}
                className="min-h-11 min-w-0 flex-1 resize-none bg-transparent px-2 py-2 text-base leading-snug outline-none placeholder:text-[#60766a] sm:text-sm"
              />
              <Button
                type="submit"
                disabled={busy || !draft.trim()}
                className="min-h-11 rounded-lg bg-[#24634c] px-3 text-white hover:bg-[#194c3a]"
              >
                <Send size={16} aria-hidden="true" />
                {t("Send")}
              </Button>
            </div>
            <div className="mt-2 flex flex-wrap justify-between gap-x-3 gap-y-1 text-[11px] leading-snug text-[#536e61]">
              <p className="flex items-start gap-1.5">
                <LockKeyhole
                  size={12}
                  aria-hidden="true"
                  className="mt-px shrink-0"
                />
                {t(
                  "Messages go to NVIDIA. Workspace results stay in KriyoPay.",
                )}
              </p>
              {!compact && (
                <p className="hidden [@media(pointer:fine)]:block">
                  {t("Enter to send · Shift+Enter for a new line")}
                </p>
              )}
            </div>
          </div>
        </form>
      </section>
    </div>
  );
}
