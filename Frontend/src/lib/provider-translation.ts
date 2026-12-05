import {
  providerMessageLimit,
  type ProviderLanguage,
} from "./provider-message-text";

export type { ProviderLanguage } from "./provider-message-text";
export type ProviderTranslationRequest = {
  id: number;
  language: ProviderLanguage;
  text: string;
};
export type ProviderTranslationResponse = { id: number; translated?: string };

const cache = new Map<string, string>();
const pending = new Map<string, Promise<string | undefined>>();
const requests = new Map<number, (value?: string) => void>();
let worker: Worker | undefined;
let nextId = 0;
let retryAfter = 0;

function resetWorker() {
  worker?.terminate();
  worker = undefined;
  retryAfter = Date.now() + 15_000;
  for (const complete of requests.values()) complete();
}

function getWorker() {
  if (worker) return worker;
  const instance = new Worker(
    new URL("./provider-translation.worker.ts", import.meta.url),
    { type: "module" },
  );
  instance.addEventListener(
    "message",
    (event: MessageEvent<ProviderTranslationResponse>) => {
      requests.get(event.data.id)?.(event.data.translated);
    },
  );
  instance.addEventListener("error", () => {
    if (worker === instance) resetWorker();
  });
  instance.addEventListener("messageerror", () => {
    if (worker === instance) resetWorker();
  });
  worker = instance;
  return instance;
}

function translateInBrowser(language: ProviderLanguage, text: string) {
  if (
    typeof Worker === "undefined" ||
    requests.size >= 64 ||
    Date.now() < retryAfter
  )
    return Promise.resolve(undefined);

  return new Promise<string | undefined>((resolve) => {
    const id = ++nextId;
    const complete = (translation?: string) => {
      clearTimeout(timer);
      requests.delete(id);
      resolve(translation);
    };
    const timer = setTimeout(resetWorker, 90_000);
    requests.set(id, complete);
    try {
      getWorker().postMessage({
        id,
        language,
        text,
      } satisfies ProviderTranslationRequest);
    } catch {
      resetWorker();
    }
  });
}

async function translateViaAppServer(
  language: ProviderLanguage,
  text: string,
  controller: AbortController,
) {
  const timeout = setTimeout(() => controller.abort(), 15_000);
  try {
    const response = await fetch("/api/provider-translation", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language, text }),
      signal: controller.signal,
      cache: "no-store",
    });
    if (!response.ok) return undefined;
    const result = (await response.json()) as { translated?: unknown };
    return typeof result.translated === "string" && result.translated.trim()
      ? result.translated
      : undefined;
  } catch {
    return undefined;
  } finally {
    clearTimeout(timeout);
  }
}

async function translateWithFallback(language: ProviderLanguage, text: string) {
  const browser = translateInBrowser(language, text);
  if (typeof navigator !== "undefined" && navigator.onLine === false)
    return browser;
  const controller = new AbortController();
  let cancelGracePeriod = () => {};
  const gracePeriod = new Promise<undefined>((resolve) => {
    const timer = setTimeout(resolve, 3_000);
    cancelGracePeriod = () => clearTimeout(timer);
  });
  // A failed or stalled browser download should not hold up the packaged server model.
  const server = Promise.race([browser, gracePeriod]).then(
    (translation) =>
      translation ?? translateViaAppServer(language, text, controller),
  );
  try {
    return await Promise.race([
      browser.then((translation) => translation ?? server),
      server.then((translation) => translation ?? browser),
    ]);
  } finally {
    cancelGracePeriod();
    controller.abort();
  }
}

export function translateProviderMessage(
  language: ProviderLanguage,
  text: string,
): Promise<string | undefined> {
  if (
    !/[a-z]{2}/i.test(text) ||
    text.length > providerMessageLimit ||
    /[\u0900-\u097f]/u.test(text)
  ) {
    return Promise.resolve(undefined);
  }
  const key = JSON.stringify([language, text]);
  const saved = cache.get(key);
  if (saved) return Promise.resolve(saved);
  const active = pending.get(key);
  if (active) return active;
  if (pending.size >= 64) return Promise.resolve(undefined);

  const result = translateWithFallback(language, text)
    .then((translation) => {
      if (translation) {
        const oldest = cache.keys().next().value;
        if (cache.size >= 256 && oldest !== undefined) cache.delete(oldest);
        cache.set(key, translation);
      }
      return translation;
    })
    .finally(() => pending.delete(key));
  pending.set(key, result);
  return result;
}
