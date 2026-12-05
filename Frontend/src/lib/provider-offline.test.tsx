import { afterEach, expect, it, vi } from "vitest";
import assets from "./provider-offline-assets.json";
import {
  downloadOfflineProviderTranslation,
  offlineProviderTranslationReady,
} from "./provider-offline";

afterEach(() => vi.unstubAllGlobals());

it("resumes an interrupted download and requires both languages before reporting ready", async () => {
  const stored = new Set<string>();
  const cache = {
    keys: async () => [...stored].map((url) => new Request(url)),
    add: vi.fn(async (request: Request) => {
      if (request.url.endsWith(assets.wasmBinary))
        throw new Error("Disconnected");
      stored.add(request.url);
    }),
  };
  vi.stubGlobal("caches", { has: async () => true, open: async () => cache });
  vi.stubGlobal("navigator", { serviceWorker: { controller: {} } });
  vi.stubGlobal(
    "Request",
    class {
      constructor(readonly url: string) {}
    },
  );

  await expect(downloadOfflineProviderTranslation()).rejects.toThrow(
    "Disconnected",
  );
  await expect(offlineProviderTranslationReady()).resolves.toBe(false);
  expect(stored.size).toBe(3);

  cache.add.mockClear();
  cache.add.mockImplementation(async (request) => {
    stored.add(request.url);
  });
  await downloadOfflineProviderTranslation();

  const downloaded = cache.add.mock.calls.map(([request]) => request.url);
  expect(downloaded.some((url) => url.endsWith(assets.wasmBinary))).toBe(true);
  expect(downloaded.some((url) => url.includes("/Paar-en-hi/onnx/"))).toBe(
    true,
  );
  expect(downloaded.some((url) => url.includes("/Paar-en-mr/onnx/"))).toBe(
    true,
  );
  expect(downloaded.some((url) => url.endsWith(assets.runtimeModule))).toBe(
    false,
  );
  await expect(offlineProviderTranslationReady()).resolves.toBe(true);

  stored.delete(downloaded.find((url) => url.includes("/Paar-en-mr/onnx/"))!);
  await expect(offlineProviderTranslationReady()).resolves.toBe(false);
});
