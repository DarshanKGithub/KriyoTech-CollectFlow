import "@testing-library/jest-dom/vitest";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { LanguageProvider, useLanguage } from "@/components/language-provider";
import {
  applyFieldErrors,
  useFieldFeedback,
  ValidatedForm,
} from "@/components/form-validation";
import { WorkflowFeedback } from "@/components/workflow-feedback";

function ServerFeedback() {
  const { setLanguage } = useLanguage();
  const name = useFieldFeedback("lines.0.name");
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
      <output>{name.error}</output>
      <WorkflowFeedback
        message="Request was throttled. Expected available in 32 seconds."
        severity="error"
      />
    </>
  );
}

afterEach(() => {
  cleanup();
  localStorage.clear();
  document.documentElement.lang = "en";
});

test("retranslates existing API and nested field errors when the language changes", () => {
  render(
    <LanguageProvider>
      <ValidatedForm
        aria-label="Server response test"
        onSubmit={(event) => event.preventDefault()}
      >
        <ServerFeedback />
      </ValidatedForm>
    </LanguageProvider>,
  );

  const payload = {
    error: {
      code: "VALIDATION_ERROR",
      details: {
        lines: [
          {
            name: [
              "This field is required.",
              "Ensure this field has at least 12 characters.",
            ],
          },
        ],
      },
    },
  };
  const form = screen.getByRole<HTMLFormElement>("form");
  act(() => applyFieldErrors(form, payload));
  expect(screen.getByRole("status")).toHaveTextContent(
    "This field is required. Ensure this field has at least 12 characters.",
  );

  fireEvent.click(screen.getByRole("button", { name: "Hindi" }));
  expect(screen.getByRole("status")).toHaveTextContent(
    "यह फ़ील्ड भरना ज़रूरी है। इस फ़ील्ड में कम से कम 12 अक्षर डालें।",
  );
  expect(screen.getByRole("alert")).toHaveTextContent(
    "32 सेकंड बाद फिर कोशिश करें।",
  );

  fireEvent.click(screen.getByRole("button", { name: "Marathi" }));
  expect(screen.getByRole("status")).toHaveTextContent(
    "हे फील्ड भरणे आवश्यक आहे. या फील्डमध्ये किमान 12 अक्षरे टाका.",
  );
  expect(screen.getByRole("alert")).toHaveTextContent(
    "32 सेकंदांनंतर पुन्हा प्रयत्न करा.",
  );

  fireEvent.click(screen.getByRole("button", { name: "English" }));
  expect(screen.getByRole("alert")).toHaveTextContent(
    "Expected available in 32 seconds.",
  );
  expect(payload.error.code).toBe("VALIDATION_ERROR");
});
