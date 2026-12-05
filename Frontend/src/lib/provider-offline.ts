import assets from "./provider-offline-assets.json";
import models from "./provider-models.json";

const urls = [
  assets.runtimeModule,
  assets.onnxModule,
  `${assets.assetPath}/wasm/${assets.wasmFactory}`,
  `${assets.assetPath}/wasm/${assets.wasmBinary}`,
  ...Object.values(models).flatMap((model) =>
    Object.keys(model.assets).map(
      (asset) => `${assets.assetPath}/models/${model.name}/${asset}`,
    ),
  ),
];

function assetUrl(url: string) {
  return new URL(url, location.origin).href;
}

export async function offlineProviderTranslationReady() {
  if (typeof caches === "undefined") return false;
  try {
    if (!(await caches.has(assets.cacheName))) return false;
    const cache = await caches.open(assets.cacheName);
    // Only inspect the cache keys. Reading the response bodies would consume model-sized memory.
    const available = new Set(
      (await cache.keys()).map((request) => request.url),
    );
    return urls.every((url) => available.has(assetUrl(url)));
  } catch {
    return false;
  }
}

let installing: Promise<void> | undefined;

export function downloadOfflineProviderTranslation() {
  if (installing) return installing;
  installing = (async () => {
    if (!navigator.serviceWorker?.controller)
      throw new Error("Offline storage is not ready.");
    const cache = await caches.open(assets.cacheName);
    const available = new Set(
      (await cache.keys()).map((request) => request.url),
    );
    // Keep completed files if a download is interrupted so retrying resumes the pack.
    for (const url of urls) {
      if (!available.has(assetUrl(url))) {
        await cache.add(
          new Request(assetUrl(url), { signal: AbortSignal.timeout(120_000) }),
        );
      }
    }
    if (!(await offlineProviderTranslationReady()))
      throw new Error("The offline translation pack is incomplete.");
  })().finally(() => {
    installing = undefined;
  });
  return installing;
}
