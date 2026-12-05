import { providerMessageLimit } from "@/lib/provider-message-text";
import { translateProviderOnServer } from "@/lib/provider-translation-server";

export const runtime = "nodejs";

const bodyLimit = 16 * 1024;
let outstanding = 0;

function json(value: object, status = 200) {
  return Response.json(value, {
    status,
    headers: { "Cache-Control": "no-store" },
  });
}

async function readBody(request: Request) {
  if (
    !request.body ||
    Number(request.headers.get("content-length")) > bodyLimit
  )
    return undefined;
  const reader = request.body.getReader();
  const decoder = new TextDecoder();
  let bytes = 0;
  let jsonText = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return JSON.parse(jsonText + decoder.decode());
    bytes += value.byteLength;
    if (bytes > bodyLimit) {
      void reader.cancel().catch(() => {});
      return undefined;
    }
    jsonText += decoder.decode(value, { stream: true });
  }
}

export async function POST(request: Request) {
  const fetchSite = request.headers.get("sec-fetch-site");
  if (
    fetchSite !== "same-origin" &&
    (fetchSite || request.headers.get("origin") !== new URL(request.url).origin)
  ) {
    return json({}, 403);
  }
  if (
    !/^application\/json(?:;|$)/i.test(
      request.headers.get("content-type") ?? "",
    )
  )
    return json({}, 415);

  const input: { language?: unknown; text?: unknown } | undefined =
    await readBody(request).catch(() => undefined);
  const { language, text } = input ?? {};
  if (
    (language !== "hi" && language !== "mr") ||
    typeof text !== "string" ||
    !/[a-z]{2}/i.test(text) ||
    text.length > providerMessageLimit
  )
    return json({}, 400);

  if (outstanding >= 24) return json({}, 503);
  outstanding++;
  try {
    const translated = await translateProviderOnServer(
      language,
      text,
      request.signal,
    );
    return translated ? json({ translated }) : json({}, 422);
  } catch {
    return json({}, 503);
  } finally {
    outstanding--;
  }
}
