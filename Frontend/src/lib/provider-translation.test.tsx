import { afterEach, expect, test, vi } from "vitest";

class SilentWorker extends EventTarget {
  postMessage() {}
  terminate() {}
}

afterEach(() => {
  vi.clearAllTimers();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.resetModules();
});

test("uses the full same-origin server translation when the browser model fails", async () => {
  class FailedWorker extends SilentWorker {
    postMessage() {
      queueMicrotask(() => this.dispatchEvent(new Event("error")));
    }
  }
  vi.stubGlobal("Worker", FailedWorker);
  const source = "The gateway held the transfer for further verification.";
  const translated = "गेटवेने पुढील पडताळणीसाठी हस्तांतरण थांबवले.";
  const fetchResponse = vi
    .fn()
    .mockResolvedValue(Response.json({ translated }));
  vi.stubGlobal("fetch", fetchResponse);
  const { translateProviderMessage } = await import("./provider-translation");

  await expect(translateProviderMessage("mr", source)).resolves.toBe(
    translated,
  );
  expect(fetchResponse).toHaveBeenCalledWith(
    "/api/provider-translation",
    expect.objectContaining({
      method: "POST",
      body: JSON.stringify({ language: "mr", text: source }),
      cache: "no-store",
    }),
  );
  await expect(translateProviderMessage("mr", source)).resolves.toBe(
    translated,
  );
  expect(fetchResponse).toHaveBeenCalledTimes(1);
});

test("uses the server before a stalled browser reaches its download timeout", async () => {
  vi.useFakeTimers();
  vi.stubGlobal("Worker", SilentWorker);
  const translated = "सेवा ने पहचान की पुष्टि करने तक अनुरोध रोक दिया।";
  const fetchResponse = vi
    .fn()
    .mockResolvedValue(Response.json({ translated }));
  vi.stubGlobal("fetch", fetchResponse);
  const { translateProviderMessage } = await import("./provider-translation");
  const pending = translateProviderMessage(
    "hi",
    "The service paused the request pending authentication.",
  );
  expect(fetchResponse).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(3_000);
  await expect(pending).resolves.toBe(translated);
});

test("uses a ready browser translation without sending the message to the server", async () => {
  const translated = "प्रदाता ने अनुरोध स्वीकार कर लिया।";
  class ReadyWorker extends SilentWorker {
    postMessage(request?: { id: number }) {
      queueMicrotask(() =>
        this.dispatchEvent(
          new MessageEvent("message", {
            data: { id: request?.id, translated },
          }),
        ),
      );
    }
  }
  vi.stubGlobal("Worker", ReadyWorker);
  const fetchResponse = vi.fn();
  vi.stubGlobal("fetch", fetchResponse);
  const { translateProviderMessage } = await import("./provider-translation");

  await expect(
    translateProviderMessage("hi", "The provider accepted the request."),
  ).resolves.toBe(translated);
  expect(fetchResponse).not.toHaveBeenCalled();
});
