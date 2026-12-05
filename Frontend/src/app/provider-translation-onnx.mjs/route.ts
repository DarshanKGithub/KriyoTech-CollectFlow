import { readFile } from "node:fs/promises";
import path from "node:path";

export const dynamic = "force-static";

export async function GET() {
  const runtime = await readFile(
    path.join(
      process.cwd(),
      "node_modules/onnxruntime-web/dist/ort.webgpu.bundle.min.mjs",
    ),
    "utf8",
  );
  return new Response(runtime, {
    headers: {
      "Content-Type": "text/javascript; charset=utf-8",
      "Cache-Control": "public, max-age=3600",
    },
  });
}
