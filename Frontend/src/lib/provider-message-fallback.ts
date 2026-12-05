import type { ProviderLanguage } from "./provider-translation";

const copy = {
  hi: {
    generic: "सेवा से एक संदेश मिला है।",
    timeout: "सेवा से समय पर जवाब नहीं मिला।",
    rateLimit: "सेवा ने अनुरोधों की सीमा लागू की है।",
    authentication: "सेवा पहचान की पुष्टि नहीं कर सकी।",
    permission: "सेवा ने इस कार्रवाई की अनुमति नहीं दी।",
    unavailable: "सेवा अभी उपलब्ध नहीं है।",
    declined: "सेवा ने अनुरोध अस्वीकार किया।",
    unreadable: "सेवा का जवाब पढ़ा नहीं जा सका।",
    error: "सेवा ने एक त्रुटि की सूचना दी।",
    translating: "पूरे संदेश का अनुवाद हो रहा है…",
    showOriginal: "मूल संदेश देखें",
    hideOriginal: "मूल संदेश छिपाएँ",
  },
  mr: {
    generic: "सेवेकडून एक संदेश आला आहे.",
    timeout: "सेवेकडून वेळेत प्रतिसाद मिळाला नाही.",
    rateLimit: "सेवेने विनंत्यांची मर्यादा लागू केली आहे.",
    authentication: "सेवेला ओळख पडताळता आली नाही.",
    permission: "सेवेने या कृतीस परवानगी दिली नाही.",
    unavailable: "सेवा सध्या उपलब्ध नाही.",
    declined: "सेवेने विनंती नाकारली.",
    unreadable: "सेवेचा प्रतिसाद वाचता आला नाही.",
    error: "सेवेने एक त्रुटी कळवली.",
    translating: "संपूर्ण संदेशाचे भाषांतर होत आहे…",
    showOriginal: "मूळ संदेश पाहा",
    hideOriginal: "मूळ संदेश लपवा",
  },
} as const;

const knownMessages = [
  [
    "timeout",
    /^(?:HTTP(?:\s+error)?\s+(?:408|504)\b|(?:connection|request|gateway) (?:timed out|timeout)\b|gateway_timeout\b)/i,
  ],
  [
    "rateLimit",
    /^(?:HTTP(?:\s+error)?\s+429\b|too many requests\b|rate limit exceeded\b|rate_limit_exceeded\b)/i,
  ],
  [
    "authentication",
    /^(?:HTTP(?:\s+error)?\s+401\b|authentication failed\b|invalid (?:api key|credentials|(?:access )?token)\b)/i,
  ],
  [
    "permission",
    /^(?:HTTP(?:\s+error)?\s+403\b|forbidden\b|access denied\b|permission denied\b)/i,
  ],
  [
    "unavailable",
    /^(?:HTTP(?:\s+error)?\s+(?:502|503)\b|service (?:temporarily )?unavailable\b|bad gateway\b)/i,
  ],
  [
    "declined",
    /^(?:(?:card|payment|transaction|authorization) (?:was )?declined\b|(?:the )?(?:issuer|bank) declined (?:the|this|your) (?:payment|transaction|authorization|request)\b|card_declined\b)/i,
  ],
  ["unreadable", /^JSON parse error\s*-/i],
  ["error", /^Unexpected error\s*:/i],
] as const;

export function providerMessageFallback(
  language: ProviderLanguage,
  source: string,
) {
  // Only summarize explicit outcomes. Provider prose can describe an uncertain payment or delivery.
  const kind =
    knownMessages.find(([, pattern]) => pattern.test(source.trim()))?.[0] ??
    "generic";
  const { showOriginal, hideOriginal, translating } = copy[language];
  return {
    text: copy[language][kind],
    showOriginal,
    hideOriginal,
    translating,
    // These catalog templates append free-form diagnostics that can still be in English.
    hasRawDiagnostic: kind === "unreadable" || kind === "error",
  };
}
