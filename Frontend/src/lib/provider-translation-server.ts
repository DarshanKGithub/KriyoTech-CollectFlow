import path from "node:path";
import {
  env,
  pipeline,
  type TranslationPipeline,
} from "@huggingface/transformers";
import { translateProviderText } from "./provider-message-text";
import models from "./provider-models.json";
import type { ProviderLanguage } from "./provider-translation";

env.allowLocalModels = true;
env.allowRemoteModels = false;
env.localModelPath = path.join(process.cwd(), ".provider-models");
env.useFSCache = false;

const translators = new Map<ProviderLanguage, Promise<TranslationPipeline>>();
let queue: Promise<unknown> = Promise.resolve();

function getTranslator(language: ProviderLanguage) {
  const existing = translators.get(language);
  if (existing) return existing;
  const pending = pipeline("translation", models[language].name, {
    dtype: "q8",
    device: "cpu",
    local_files_only: true,
    session_options: { intraOpNumThreads: 2, interOpNumThreads: 1 },
  });
  translators.set(language, pending);
  void pending.catch(() => translators.delete(language));
  return pending;
}

export function translateProviderOnServer(
  language: ProviderLanguage,
  text: string,
  signal: AbortSignal,
) {
  const job = queue.then(() => {
    if (signal.aborted) return undefined;
    return translateProviderText(text, language, async (inputs) => {
      const model = await getTranslator(language);
      return (await model(inputs, { max_new_tokens: 180, num_beams: 1 })).map(
        (result) => result.translation_text,
      );
    });
  });
  queue = job.catch(() => {});
  return job;
}
