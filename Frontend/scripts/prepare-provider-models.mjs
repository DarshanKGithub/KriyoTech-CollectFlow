import { createHash, randomUUID } from "node:crypto";
import { createReadStream, createWriteStream } from "node:fs";
import { mkdir, readFile, rename, rm } from "node:fs/promises";
import { dirname, join } from "node:path";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";
import { fileURLToPath } from "node:url";

const models = JSON.parse(
  await readFile(
    new URL("../src/lib/provider-models.json", import.meta.url),
    "utf8",
  ),
);
const cache = fileURLToPath(new URL("../.provider-models/", import.meta.url));

async function matchesHash(path, expected) {
  try {
    const hash = createHash("sha256");
    for await (const chunk of createReadStream(path)) hash.update(chunk);
    return hash.digest("hex") === expected;
  } catch (error) {
    if (error.code === "ENOENT") return false;
    throw error;
  }
}

async function prepareAsset(model, asset, digest) {
  const target = join(cache, model.name, asset);
  if (await matchesHash(target, digest)) return;

  await mkdir(dirname(target), { recursive: true });
  const temporary = target + "." + randomUUID() + ".part";
  const url = new URL(
    `/${model.name}/resolve/${model.revision}/${asset}`,
    "https://huggingface.co",
  );
  try {
    const response = await fetch(url, { signal: AbortSignal.timeout(180_000) });
    if (!response.ok || !response.body)
      throw new Error(`model download returned HTTP ${response.status}`);
    await pipeline(
      Readable.fromWeb(response.body),
      createWriteStream(temporary, { flags: "wx" }),
    );
    if (!(await matchesHash(temporary, digest)))
      throw new Error("model asset checksum did not match");
    await rename(temporary, target);
  } catch (error) {
    throw new Error(
      `Could not prepare ${model.name}/${asset}: ${error.message}`,
      { cause: error },
    );
  } finally {
    await rm(temporary, { force: true });
  }
}

for (const model of Object.values(models)) {
  for (const [asset, digest] of Object.entries(model.assets))
    await prepareAsset(model, asset, digest);
}
