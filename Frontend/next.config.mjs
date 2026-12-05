import withPWA from "next-pwa";
import { readFileSync } from "node:fs";

const offlineAssets = JSON.parse(
  readFileSync(
    new URL("./src/lib/provider-offline-assets.json", import.meta.url),
    "utf8",
  ),
);

const nextConfig = {
  output: process.env.NEXT_LOCAL_PREVIEW === "1" ? undefined : "standalone",
  distDir: process.env.NEXT_DIST_DIR || ".next",
  serverExternalPackages: ["@huggingface/transformers", "onnxruntime-node"],
  outputFileTracingIncludes: {
    "/api/provider-translation": [
      "./.provider-models/**/*",
      "./node_modules/onnxruntime-node/**/*",
    ],
    "/api/provider-translation-assets/**": [
      "./.provider-models/**/*",
      `./node_modules/onnxruntime-web/dist/${offlineAssets.wasmFactory}`,
      `./node_modules/onnxruntime-web/dist/${offlineAssets.wasmBinary}`,
    ],
  },
};

const withPWAConfig = withPWA({
  dest: "public",
  register: true,
  skipWaiting: true,
  disable: process.env.NODE_ENV === "development",
  // The App Router manifest is build metadata and is not served at /_next/app-build-manifest.json.
  buildExcludes: ["app-build-manifest.json"],
  runtimeCaching: [
    {
      urlPattern: ({ url, sameOrigin }) =>
        sameOrigin &&
        (url.pathname.startsWith("/api/provider-translation-assets/") ||
          ((url.pathname === "/provider-translation-runtime.mjs" ||
            url.pathname === "/provider-translation-onnx.mjs") &&
            url.searchParams.has("pack"))),
      handler: "CacheFirst",
      options: {
        cacheName: offlineAssets.cacheName,
        cacheableResponse: { statuses: [200] },
      },
    },
    {
      urlPattern: /^https:\/\/fonts\.googleapis\.com\/.*/i,
      handler: "CacheFirst",
      options: {
        cacheName: "google-fonts",
        expiration: { maxEntries: 4, maxAgeSeconds: 365 * 24 * 60 * 60 },
      },
    },
    {
      urlPattern: /^https:\/\/fonts\.gstatic\.com\/.*/i,
      handler: "CacheFirst",
      options: {
        cacheName: "google-fonts-static",
        expiration: { maxEntries: 4, maxAgeSeconds: 365 * 24 * 60 * 60 },
      },
    },
    {
      urlPattern: /\/api\/v1\/.*/i,
      handler: "NetworkFirst",
      options: {
        cacheName: "api-cache",
        networkTimeoutSeconds: 10,
        expiration: { maxEntries: 100, maxAgeSeconds: 5 * 60 },
        cacheableResponse: { statuses: [0, 200] },
      },
    },
    {
      urlPattern: /\.(?:png|jpg|jpeg|svg|webp|ico)$/i,
      handler: "CacheFirst",
      options: {
        cacheName: "images",
        expiration: { maxEntries: 100, maxAgeSeconds: 30 * 24 * 60 * 60 },
      },
    },
  ],
});

export default withPWAConfig(nextConfig);
