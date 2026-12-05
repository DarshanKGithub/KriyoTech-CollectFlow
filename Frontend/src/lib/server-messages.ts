import hindi from "@/lib/locales/server-hi.json";
import marathi from "@/lib/locales/server-mr.json";

type ServerLanguage = "hi" | "mr";
type Template = { pieces: string[]; translation: string };

const catalogs: Record<ServerLanguage, Record<string, string>> = {
  hi: hindi,
  mr: marathi,
};
const templateIndexes = new Map<ServerLanguage, Map<string, Template[]>>();
const placeholder = /\{value(\d+)\}/g;

function getTemplates(language: ServerLanguage) {
  const cached = templateIndexes.get(language);
  if (cached) return cached;

  const index = new Map<string, Template[]>();
  const entries = Object.entries(catalogs[language]).sort(
    ([first], [second]) => second.length - first.length,
  );
  for (const [source, translation] of entries) {
    const slots = [...source.matchAll(placeholder)];
    if (!slots.length || slots.length > 4) continue;
    const pieces = source.split(/\{value\d+\}/g);
    if (
      pieces.slice(1, -1).some((piece) => !piece) ||
      pieces.join("").trim().length < 8
    )
      continue;
    const firstCharacter = pieces[0].charAt(0);
    const templates = index.get(firstCharacter) ?? [];
    templates.push({ pieces, translation });
    index.set(firstCharacter, templates);
  }
  templateIndexes.set(language, index);
  return index;
}

function matchTemplate(
  message: string,
  pieces: string[],
): string[] | undefined {
  const prefix = pieces[0];
  const suffix = pieces[pieces.length - 1];
  if (!message.startsWith(prefix) || !message.endsWith(suffix))
    return undefined;
  const end = message.length - suffix.length;
  let start = prefix.length;
  const values = [];
  for (const separator of pieces.slice(1, -1)) {
    const boundary = message.indexOf(separator, start);
    if (boundary <= start || boundary >= end) return undefined;
    values.push(message.slice(start, boundary));
    start = boundary + separator.length;
  }
  if (end <= start) return undefined;
  values.push(message.slice(start, end));
  return values;
}

export function translateServerMessage(
  language: ServerLanguage,
  source: string,
): string | undefined {
  const catalog = catalogs[language];
  if (Object.hasOwn(catalog, source)) return catalog[source];
  if (source.length > 700) return undefined;

  if (!source) return undefined;
  const index = getTemplates(language);
  const candidates = [
    ...(index.get(source.charAt(0)) ?? []),
    ...(index.get("") ?? []),
  ];
  for (const { pieces, translation } of candidates) {
    const values = matchTemplate(source, pieces);
    if (values)
      return translation.replace(
        placeholder,
        (token, position: string) => values[Number(position) - 1] ?? token,
      );
  }
  return undefined;
}
