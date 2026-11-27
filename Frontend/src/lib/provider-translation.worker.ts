import type { TranslationPipeline } from "@huggingface/transformers";
import { translateProviderText } from "./provider-message-text";
import models from "./provider-models.json";
import assets from "./provider-offline-assets.json";
import { offlineProviderTranslationReady } from "./provider-offline";
import type { ProviderTranslationRequest, ProviderTranslationResponse } from "./provider-translation";

const translators = new Map<string, Promise<TranslationPipeline>>();
type TranslationRuntime = typeof import("@huggingface/transformers");
type WasmPaths = NonNullable<TranslationRuntime["env"]["backends"]["onnx"]["wasm"]>["wasmPaths"];
let runtime: Promise<{
  library: TranslationRuntime;
  wasmPaths: WasmPaths;
  useBrowserCache: boolean;
  useWasmCache: boolean;
}> | undefined;

function getRuntime() {
  if (runtime) return runtime;
  const url = new URL(assets.runtimeModule, self.location.origin).href;
  runtime = import(/* webpackIgnore: true */ url).then((library: TranslationRuntime) => {
    const { wasm } = library.env.backends.onnx;
    if (wasm) wasm.numThreads = 1;
    return {
      library,
      wasmPaths: wasm?.wasmPaths,
      useBrowserCache: library.env.useBrowserCache,
      useWasmCache: library.env.useWasmCache,
    };
  }).catch(error => {
    runtime = undefined;
    throw error;
  });
  return runtime;
}

function getTranslator(language: ProviderTranslationRequest["language"]) {
  const model = models[language];
  const existing = translators.get(language);
  if (existing) return existing;
  const pending = Promise.all([getRuntime(), offlineProviderTranslationReady()]).then(async ([runtime, offline]) => {
    const { env, pipeline } = runtime.library;
    env.allowLocalModels = offline;
    env.allowRemoteModels = !offline;
    env.useBrowserCache = !offline && runtime.useBrowserCache;
    env.useWasmCache = !offline && runtime.useWasmCache;
    if (offline) env.localModelPath = new URL(`${assets.assetPath}/models/`, self.location.origin).href;
    if (env.backends.onnx.wasm) {
      env.backends.onnx.wasm.wasmPaths = offline ? {
        mjs: new URL(`${assets.assetPath}/wasm/${assets.wasmFactory}`, self.location.origin).href,
        wasm: new URL(`${assets.assetPath}/wasm/${assets.wasmBinary}`, self.location.origin).href,
      } : runtime.wasmPaths;
    }
    const options = {
      revision: model.revision, dtype: "q8", device: "wasm", local_files_only: offline,
    } as const;
    if (!offline) return pipeline("translation", model.name, options);

    // The pipeline factory discovers its components with HEAD requests. The offline pack contains GET responses.
    const { AutoModelForSeq2SeqLM, AutoTokenizer, TranslationPipeline } = runtime.library;
    const [translator, tokenizer] = await Promise.all([
      AutoModelForSeq2SeqLM.from_pretrained(model.name, options),
      AutoTokenizer.from_pretrained(model.name, options),
    ]);
    return new TranslationPipeline({ task: "translation", model: translator, tokenizer });
  });
  translators.set(language, pending);
  void pending.catch(() => translators.delete(language));
  return pending;
}

async function translate({ text, language }: ProviderTranslationRequest) {
  return translateProviderText(text, language, async inputs => {
    const model = await getTranslator(language);
    return (await model(inputs, { max_new_tokens: 180, num_beams: 1 })).map(result => result.translation_text);
  });
}

let queue = Promise.resolve();
self.addEventListener("message", (event: MessageEvent<ProviderTranslationRequest>) => {
  const request = event.data;
  queue = queue.then(async () => {
    let translated: string | undefined;
    try {
      translated = await translate(request);
    } catch {
      // The client can use the packaged server model if the browser model fails.
    }
    self.postMessage({ id: request.id, translated } satisfies ProviderTranslationResponse);
  });
});
