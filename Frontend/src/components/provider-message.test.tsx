import "@testing-library/jest-dom/vitest";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { LanguageProvider, useLanguage } from "@/components/language-provider";
import { ProviderMessage } from "@/components/provider-message";
import { translateProviderMessage } from "@/lib/provider-translation";
import {
  protectProviderValues,
  restoreProviderValues,
} from "@/lib/provider-message-text";

vi.mock("@/lib/provider-translation", () => ({
  translateProviderMessage: vi.fn(),
}));

function TestNotice({ message }: { message: string }) {
  const { setLanguage } = useLanguage();
  return (
    <>
      <button type="button" onClick={() => setLanguage("hi")}>
        Hindi
      </button>
      <button type="button" onClick={() => setLanguage("mr")}>
        Marathi
      </button>
      <button type="button" onClick={() => setLanguage("en")}>
        English
      </button>
      <p role="alert">
        <ProviderMessage message={message} />
      </p>
    </>
  );
}

afterEach(() => {
  cleanup();
  localStorage.clear();
  document.documentElement.lang = "en";
  vi.resetAllMocks();
});

test("translates new provider notices and ignores a completed request for a previous language", async () => {
  let finishHindi: (value: string) => void = () => {};
  vi.mocked(translateProviderMessage).mockImplementation((language) =>
    language === "hi"
      ? new Promise((resolve) => {
          finishHindi = resolve;
        })
      : Promise.resolve("बँकेने विनंती नाकारली."),
  );
  const message = "The issuer declined this authorization.";
  render(
    <LanguageProvider>
      <TestNotice message={message} />
    </LanguageProvider>,
  );
  expect(screen.getByRole("alert")).toHaveTextContent(message);
  expect(translateProviderMessage).not.toHaveBeenCalled();

  fireEvent.click(screen.getByRole("button", { name: "Hindi" }));
  expect(translateProviderMessage).toHaveBeenCalledWith("hi", message);
  expect(screen.getByRole("alert")).toHaveTextContent(
    "पूरे संदेश का अनुवाद हो रहा है…",
  );
  expect(screen.getByRole("alert")).not.toHaveTextContent(message);
  expect(
    screen.queryByRole("button", { name: "मूल संदेश देखें" }),
  ).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Marathi" }));
  expect(await screen.findByText("बँकेने विनंती नाकारली.")).toBeVisible();
  expect(
    screen.queryByRole("button", { name: "मूळ संदेश पाहा" }),
  ).not.toBeInTheDocument();
  await act(async () => finishHindi("बैंक ने अनुरोध अस्वीकार किया।"));
  expect(screen.getByRole("alert")).toHaveTextContent("बँकेने विनंती नाकारली.");

  fireEvent.click(screen.getByRole("button", { name: "English" }));
  expect(screen.getByRole("alert")).toHaveTextContent(message);
});

test("keeps an offline provider error in the selected language and reveals the source on request", async () => {
  vi.mocked(translateProviderMessage).mockResolvedValue(undefined);
  localStorage.setItem("kriyopay_language", "hi");
  const message = "HTTP 504: Acquirer gave no response for payment pay_Test85.";
  render(
    <LanguageProvider>
      <TestNotice message={message} />
    </LanguageProvider>,
  );

  expect(await screen.findByText("सेवा से समय पर जवाब नहीं मिला।")).toBeVisible();
  expect(screen.getByRole("alert")).not.toHaveTextContent(message);
  fireEvent.click(screen.getByRole("button", { name: "मूल संदेश देखें" }));
  expect(screen.getByText(message)).toBeVisible();
  expect(screen.getByRole("button", { name: "मूल संदेश छिपाएँ" })).toHaveAttribute(
    "aria-expanded",
    "true",
  );

  fireEvent.click(screen.getByRole("button", { name: "Marathi" }));
  expect(
    await screen.findByText("सेवेकडून वेळेत प्रतिसाद मिळाला नाही."),
  ).toBeVisible();
  expect(screen.queryByText(message)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "English" }));
  expect(screen.getByRole("alert")).toHaveTextContent(message);
});

test("uses a neutral localized message when an unrecognized provider response cannot be translated", async () => {
  vi.mocked(translateProviderMessage).mockRejectedValue(
    new Error("Model download failed"),
  );
  localStorage.setItem("kriyopay_language", "mr");
  const message = "Clearing network sent an unrecognized transaction state.";
  render(
    <LanguageProvider>
      <TestNotice message={message} />
    </LanguageProvider>,
  );

  expect(await screen.findByText("सेवेकडून एक संदेश आला आहे.")).toBeVisible();
  expect(screen.getByRole("alert")).not.toHaveTextContent(message);
  fireEvent.click(screen.getByRole("button", { name: "मूळ संदेश पाहा" }));
  expect(screen.getByText(message)).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "मूळ संदेश लपवा" }));
  expect(screen.queryByText(message)).not.toBeInTheDocument();
});

test("uses the existing catalog without requesting model inference", () => {
  localStorage.setItem("kriyopay_language", "hi");
  render(
    <LanguageProvider>
      <TestNotice message="This field is required." />
    </LanguageProvider>,
  );
  expect(screen.getByRole("alert")).toHaveTextContent("यह फ़ील्ड भरना ज़रूरी है।");
  expect(translateProviderMessage).not.toHaveBeenCalled();
});

test("keeps free-form diagnostics out of a localized catalog template when the model is unavailable", async () => {
  vi.mocked(translateProviderMessage).mockResolvedValue(undefined);
  localStorage.setItem("kriyopay_language", "hi");
  const message =
    "Unexpected error: Settlement processor returned an invalid signature.";
  render(
    <LanguageProvider>
      <TestNotice message={message} />
    </LanguageProvider>,
  );

  expect(await screen.findByText("सेवा ने एक त्रुटि की सूचना दी।")).toBeVisible();
  expect(screen.getByRole("alert")).not.toHaveTextContent(
    "Settlement processor returned an invalid signature.",
  );
  fireEvent.click(screen.getByRole("button", { name: "मूल संदेश देखें" }));
  expect(screen.getByText(message)).toBeVisible();
});

test("restores provider identifiers and amounts exactly and rejects missing values", () => {
  const { text, values } = protectProviderValues(
    "Razorpay declined ₹1,250.50 for pay_A123.",
  );
  const [provider, amount, payment] = values.keys();
  expect(text).toBe(`${provider} declined ${amount} for ${payment}.`);
  const translated = `${payment} के लिए ${provider} ने ${amount} अस्वीकार किया।`;
  expect(restoreProviderValues(translated, values)).toBe(
    "pay_A123 के लिए Razorpay ने ₹1,250.50 अस्वीकार किया।",
  );
  expect(
    restoreProviderValues(`${payment} के लिए अनुरोध अस्वीकार हुआ।`, values),
  ).toBeUndefined();
  expect(
    restoreProviderValues(translated.replace(amount, "1" + amount), values),
  ).toBeUndefined();
});

test("preserves a held payment and the issuing bank when restoring a provider translation", () => {
  const { text, values } = protectProviderValues(
    "The processor held payment pay_Test85 while the issuing bank reviews it.",
    "mr",
  );
  const [hold, bank, reference] = values.keys();
  expect(text).toBe(
    `The processor ${hold} ${reference} while the ${bank} reviews it.`,
  );
  expect(
    restoreProviderValues(
      `प्रोसेसरने ${reference} चे ${hold}, तर ${bank} त्याची तपासणी करते.`,
      values,
    ),
  ).toBe("प्रोसेसरने pay_Test85 चे पेमेंट थांबवले, तर जारी करणारी बँक त्याची तपासणी करते.");
});
