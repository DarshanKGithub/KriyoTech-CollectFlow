"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useLanguage } from "@/components/language-provider";
import { apiFetch } from "@/lib/api";
import { apiError } from "@/lib/finance";

type Register = {
  name: string;
  endpoint: string;
  columns: readonly (readonly [string, string])[];
};
type Row = { id: string } & Record<string, string | number | boolean | null>;
type Result = {
  count: number;
  next: string | null;
  previous: string | null;
  results: Row[];
};

export function WorkspaceRegister({
  title,
  description,
  registers,
}: {
  title: string;
  description: string;
  registers: readonly [Register, ...Register[]];
}) {
  const { t } = useLanguage();
  const [register, setRegister] = useState(registers[0]);
  const [input, setInput] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    setResult(null);
    setError("");
    const query = new URLSearchParams({ page: String(page), search });
    apiFetch(`${register.endpoint}?${query}`, { signal: controller.signal })
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok)
          throw new Error(apiError(data, "Could not load records."));
        if (!controller.signal.aborted) setResult(data);
      })
      .catch((failure: Error) => {
        if (!controller.signal.aborted) setError(failure.message);
      });
    return () => controller.abort();
  }, [register, search, page, revision]);

  useEffect(() => {
    function refreshBranch() {
      setResult(null);
      setPage(1);
      setRevision((current) => current + 1);
    }
    window.addEventListener("kriyopay:branch-change", refreshBranch);
    return () =>
      window.removeEventListener("kriyopay:branch-change", refreshBranch);
  }, []);

  function submitSearch(event: FormEvent) {
    event.preventDefault();
    setPage(1);
    setSearch(input.trim());
  }

  function display(value: Row[string]) {
    if (typeof value === "boolean") return t(value ? "Active" : "Inactive");
    return value ?? "—";
  }

  return (
    <main className="mx-auto w-full min-w-0 max-w-6xl space-y-5 px-4 py-6 sm:px-6">
      <header>
        <h1 className="text-3xl font-bold tracking-tight">{t(title)}</h1>
        <p className="mt-2 text-sm text-muted-foreground">{t(description)}</p>
      </header>
      <div
        role="group"
        aria-label={t("Register view")}
        className="flex flex-wrap gap-2"
      >
        {registers.map((item) => (
          <Button
            key={item.endpoint}
            type="button"
            aria-pressed={item === register}
            variant={item === register ? "default" : "outline"}
            onClick={() => {
              setRegister(item);
              setInput("");
              setSearch("");
              setPage(1);
            }}
          >
            {t(item.name)}
          </Button>
        ))}
      </div>
      <form onSubmit={submitSearch} className="flex flex-wrap gap-2">
        <Input
          type="search"
          aria-label={t("Search records")}
          placeholder={t("Search records")}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          className="w-full sm:max-w-xs"
          maxLength={200}
        />
        <Button type="submit" variant="outline">
          {t("Search")}
        </Button>
      </form>
      {error ? (
        <div role="alert" className="flex flex-wrap items-center gap-3 text-sm">
          <p>{t(error)}</p>
          <Button
            type="button"
            variant="outline"
            onClick={() => setRevision((current) => current + 1)}
          >
            {t("Retry")}
          </Button>
        </div>
      ) : result ? (
        <>
          <div
            className="max-w-full overflow-x-auto rounded-xl border bg-card"
            tabIndex={0}
            role="region"
            aria-label={t(register.name)}
          >
            <table className="w-full text-left text-sm">
              <thead className="bg-muted">
                <tr>
                  {register.columns.map(([key, label]) => (
                    <th
                      key={key}
                      scope="col"
                      className="whitespace-nowrap px-4 py-3"
                    >
                      {t(label)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.results.map((row) => (
                  <tr key={row.id} className="border-t">
                    {register.columns.map(([key]) => (
                      <td key={key} className="px-4 py-3">
                        {display(row[key])}
                      </td>
                    ))}
                  </tr>
                ))}
                {result.results.length === 0 && (
                  <tr>
                    <td
                      colSpan={register.columns.length}
                      className="px-4 py-6 text-muted-foreground"
                    >
                      {t("No matching records")}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <span>
              {t("{value1} records", { value1: String(result.count) })}
            </span>
            <div className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={!result.previous}
                onClick={() => setPage((current) => current - 1)}
              >
                {t("Previous")}
              </Button>
              <Button
                type="button"
                variant="outline"
                disabled={!result.next}
                onClick={() => setPage((current) => current + 1)}
              >
                {t("Next")}
              </Button>
            </div>
          </div>
        </>
      ) : (
        <p role="status" className="text-sm text-muted-foreground">
          {t("Loading records…")}
        </p>
      )}
    </main>
  );
}
