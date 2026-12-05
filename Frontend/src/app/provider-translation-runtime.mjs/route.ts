import { readFile } from "node:fs/promises";
import path from "node:path";
import assets from "@/lib/provider-offline-assets.json";

export const dynamic = "force-static";

export async function GET() {
  // Serve the package's browser module without recompiling its WebAssembly loader.
  const runtime = await readFile(
    path.join(
      process.cwd(),
      "node_modules/@huggingface/transformers/dist/transformers.web.min.js",
    ),
    "utf8",
  );
  // The published ESM build uses package names that browsers cannot resolve.
  const browserModule = runtime.replace(
    /from\s*["'](?:onnxruntime-web\/webgpu|onnxruntime-common)["']/g,
    `from "${assets.onnxModule}"`,
  );
  return new Response(browserModule, {
    headers: {
      "Content-Type": "text/javascript; charset=utf-8",
      "Cache-Control": "public, max-age=3600",
    },
  });
}
