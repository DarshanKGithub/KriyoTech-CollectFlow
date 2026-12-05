"use client";

import { ChevronDown, Languages } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { languages, useLanguage } from "@/components/language-provider";
import {
  downloadOfflineProviderTranslation,
  offlineProviderTranslationReady,
} from "@/lib/provider-offline";

const offlineLabels = {
  idle: "Download Hindi and Marathi for offline use (72 MB)",
  downloading: "Downloading offline translations…",
  ready: "Hindi and Marathi are ready for offline use",
  failed: "Offline download paused. Select to retry.",
};

export function LanguagePicker() {
  const { language, setLanguage, t } = useLanguage();
  const options = Object.keys(languages) as (keyof typeof languages)[];
  const [offlineAvailable, setOfflineAvailable] = useState(false);
  const [offlineStatus, setOfflineStatus] =
    useState<keyof typeof offlineLabels>("idle");

  useEffect(() => {
    if (typeof caches === "undefined" || !navigator.serviceWorker) return;
    const serviceWorker = navigator.serviceWorker;
    const updateControl = () => setOfflineAvailable(!!serviceWorker.controller);
    updateControl();
    serviceWorker.addEventListener("controllerchange", updateControl);
    return () =>
      serviceWorker.removeEventListener("controllerchange", updateControl);
  }, []);

  function refreshOfflineStatus(open: boolean) {
    if (!open || !offlineAvailable || offlineStatus === "downloading") return;
    void offlineProviderTranslationReady().then((ready) => {
      setOfflineStatus((current) => {
        if (current === "downloading") return current;
        return ready ? "ready" : current === "ready" ? "idle" : current;
      });
    });
  }

  function downloadOffline(event: Event) {
    event.preventDefault();
    setOfflineStatus("downloading");
    void downloadOfflineProviderTranslation().then(
      () => setOfflineStatus("ready"),
      () => setOfflineStatus("failed"),
    );
  }

  return (
    <DropdownMenu onOpenChange={refreshOfflineStatus}>
      <DropdownMenuTrigger asChild>
        <Button
          type="button"
          variant="outline"
          aria-label={t("Language")}
          className="h-11 min-w-11 shrink-0 gap-2 px-2.5 sm:px-3"
        >
          <Languages size={17} aria-hidden="true" />
          <span lang={language} className="hidden sm:inline">
            {languages[language]}
          </span>
          <ChevronDown
            size={13}
            aria-hidden="true"
            className="hidden sm:block"
          />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        className="z-[1301] max-w-[min(19rem,calc(100vw-1rem))]"
      >
        <DropdownMenuRadioGroup value={language}>
          {options.map((option) => (
            <DropdownMenuRadioItem
              key={option}
              value={option}
              lang={option}
              onSelect={() => setLanguage(option)}
            >
              {languages[option]}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
        {offlineAvailable && (
          <>
            <DropdownMenuSeparator />
            <DropdownMenuItem
              disabled={
                offlineStatus === "downloading" || offlineStatus === "ready"
              }
              onSelect={downloadOffline}
            >
              <span aria-live="polite">{t(offlineLabels[offlineStatus])}</span>
            </DropdownMenuItem>
          </>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
