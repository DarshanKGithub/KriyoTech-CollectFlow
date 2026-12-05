const protectedText =
  /https?:\/\/[^\s<>"']+|\b[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}\b|\b[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}\b|\b[A-Za-z][A-Za-z\d]*(?:_[A-Za-z\d]+)+\b|\b[A-Z][A-Z\d]*(?:-[A-Z\d]+)+\b|\b[A-Za-z]+\d[A-Za-z\d]*\b|\b[A-Z][A-Z\d]+\b|\b(?:KriyoPay|KriyoTech|Razorpay|WhatsApp|Gmail|FASTag|Google|Tally|Meta)\b|(?:[₹$€£]\s*)?\b\d+(?:[,.\/:–-]\d+)*%?/g;

export const providerMessageLimit = 2000;
export type ProviderLanguage = "hi" | "mr";

const paymentTerms = [
  {
    match: /\bheld (?:the |this )?payment\b/gi,
    hi: "भुगतान रोक दिया",
    mr: "पेमेंट थांबवले",
  },
  { match: /\bissuing bank\b/gi, hi: "जारीकर्ता बैंक", mr: "जारी करणारी बँक" },
  { match: /\bon hold\b/gi, hi: "रोक पर", mr: "स्थगित" },
  { match: /\bnot paid\b/gi, hi: "भुगतान नहीं हुआ", mr: "पेमेंट झाले नाही" },
  { match: /\bnot approved\b/gi, hi: "मंज़ूरी नहीं मिली", mr: "मंजुरी मिळाली नाही" },
];

// Preserve values whose exact spelling can matter when reconciling an integration.
export function protectProviderValues(
  source: string,
  language?: ProviderLanguage,
) {
  const values = new Map<string, string>();
  let nextMarker = 927501;
  const addMarker = (value: string) => {
    while (source.includes(String(nextMarker))) nextMarker++;
    const marker = String(nextMarker++);
    values.set(marker, value);
    return marker;
  };
  let text = source;
  if (language) {
    for (const term of paymentTerms)
      text = text.replace(term.match, () => addMarker(term[language]));
  }
  text = text.replace(protectedText, (value) =>
    values.has(value) ? value : addMarker(value),
  );
  return { text, values };
}

export function restoreProviderValues(
  translation: string,
  values: Map<string, string>,
): string | undefined {
  if (/<unk>|⁇/u.test(translation)) return undefined;
  const result = translation.replace(/[०-९]/g, (digit) =>
    String(digit.charCodeAt(0) - 0x966),
  );
  const numbers = result.match(/\d+/g) ?? [];
  if (
    numbers.length !== values.size ||
    new Set(numbers).size !== values.size ||
    numbers.some((number) => !values.has(number))
  )
    return undefined;
  // Restore in one pass so a value resembling another marker stays literal.
  const restored = result
    .replace(/\d+/g, (number) => values.get(number) ?? number)
    .trim();
  return /[\u0900-\u097f]/u.test(restored) ? restored : undefined;
}

type TranslateBatch = (texts: string[]) => Promise<string[]>;

export async function translateProviderText(
  text: string,
  language: ProviderLanguage,
  translateBatch: TranslateBatch,
) {
  // Keep each input below the model's token limit without dropping paragraphs or long references.
  const parts = text
    .split(/(\r?\n+)/)
    .flatMap((line) =>
      line.length <= 240
        ? [line]
        : (line.match(/.{1,240}(?:\s+|$)|\S+\s*/gu) ?? [line]),
    );
  const prepared = parts.map((part) => protectProviderValues(part, language));
  const hasProse = (value: string) => /[a-z]{2}/i.test(value);
  const inputs = prepared
    .filter((part) => hasProse(part.text))
    .map((part) => part.text);
  const results = inputs.length ? await translateBatch(inputs) : [];
  let index = 0;
  const translations = prepared.map((part, position) => {
    const needsModel = hasProse(part.text);
    const result = needsModel ? results[index++] : part.text;
    const localized = result && restoreProviderValues(result, part.values);
    return localized
      ? parts[position].replace(/\S[\s\S]*\S|\S/u, () => localized)
      : needsModel
        ? undefined
        : parts[position];
  });
  if (translations.some((part) => part === undefined)) return undefined;
  const translation = translations.join("");
  return /[\u0900-\u097f]/u.test(translation) ? translation : undefined;
}
