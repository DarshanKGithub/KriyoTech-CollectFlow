import "@testing-library/jest-dom/vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { LanguagePicker } from "@/components/language-picker";
import { LanguageProvider, useLanguage } from "@/components/language-provider";

function TestPage() {
  const { t } = useLanguage();
  return (
    <>
      <LanguagePicker />
      <h1>{t("Overview")}</h1>
      <input aria-label={t("Notes")} />
    </>
  );
}

afterEach(() => {
  cleanup();
  localStorage.clear();
  document.documentElement.lang = "en";
});

test("switches between all three languages, keeps form input, and restores the choice after reload", () => {
  const page = (
    <LanguageProvider>
      <TestPage />
    </LanguageProvider>
  );
  const { unmount } = render(page);
  const field = screen.getByRole("textbox", { name: "Notes" });
  fireEvent.change(field, { target: { value: "Trip MH-12" } });

  const choose = (label: string, option: string) => {
    fireEvent.keyDown(screen.getByRole("button", { name: label }), {
      key: "Enter",
    });
    fireEvent.click(
      within(screen.getByRole("menu")).getByRole("menuitemradio", {
        name: option,
      }),
    );
  };

  choose("Language", "हिन्दी");
  expect(screen.getByRole("heading", { name: "अवलोकन" })).toBeInTheDocument();
  expect(document.documentElement.lang).toBe("hi");
  choose("भाषा", "मराठी");
  expect(screen.getByRole("heading", { name: "आढावा" })).toBeInTheDocument();
  expect(screen.getByRole("textbox", { name: "नोंदी" })).toBe(field);
  expect(field).toHaveValue("Trip MH-12");
  expect(document.documentElement.lang).toBe("mr");

  unmount();
  render(page);
  expect(screen.getByRole("heading", { name: "आढावा" })).toBeInTheDocument();
  choose("भाषा", "English");
  expect(screen.getByRole("heading", { name: "Overview" })).toBeInTheDocument();
  expect(document.documentElement.lang).toBe("en");
});
