import { createReadStream } from "node:fs";
import { stat } from "node:fs/promises";
import path from "node:path";
import { Readable } from "node:stream";
import assets from "@/lib/provider-offline-assets.json";
import models from "@/lib/provider-models.json";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const distribution = "node_modules/onnxruntime-web/dist";
const files = new Map<string, string>([
  [
    `v1/wasm/${assets.wasmFactory}`,
    path.join(distribution, assets.wasmFactory),
  ],
  [`v1/wasm/${assets.wasmBinary}`, path.join(distribution, assets.wasmBinary)],
  ...Object.values(models).flatMap((model) =>
    Object.keys(model.assets).map(
      (asset) =>
        [
          `v1/models/${model.name}/${asset}`,
          path.join(".provider-models", model.name, asset),
        ] as const,
    ),
  ),
]);

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ asset: string[] }> },
) {
  const { asset } = await params;
  const relative = files.get(asset.join("/"));
  if (!relative) return new Response(null, { status: 404 });

  const file = path.join(process.cwd(), relative);
  const size = await stat(file)
    .then((result) => result.size)
    .catch(() => undefined);
  if (size === undefined) return new Response(null, { status: 503 });
  const contentType = relative.endsWith(".json")
    ? "application/json"
    : relative.endsWith(".mjs")
      ? "text/javascript"
      : relative.endsWith(".wasm")
        ? "application/wasm"
        : "application/octet-stream";
  const responseBody = Readable.toWeb(
    createReadStream(file),
  ) as ReadableStream<Uint8Array>;
  return new Response(responseBody, {
    headers: {
      "Content-Type": contentType,
      "Content-Length": String(size),
      "Cache-Control": "public, max-age=31536000, immutable",
    },
  });
}
