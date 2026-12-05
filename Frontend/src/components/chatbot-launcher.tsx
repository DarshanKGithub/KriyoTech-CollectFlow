"use client";

import Dialog from "@mui/material/Dialog";
import { X } from "lucide-react";
import { useId, useState } from "react";
import { AssistantChat, ChatbotUnavailable } from "@/components/assistant-chat";
import { useLanguage } from "@/components/language-provider";
import { Button } from "@/components/ui/button";

export function ChatbotLauncher({ available }: { available: boolean }) {
  const { t } = useLanguage();
  const [open, setOpen] = useState(false);
  const titleId = useId();
  const dialogId = useId();
  const close = () => setOpen(false);

  return (
    <>
      <Button
        type="button"
        size="icon"
        aria-label={t("Open chatbot")}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? dialogId : undefined}
        title={t("Open chatbot")}
        onClick={() => setOpen(true)}
        className="fixed bottom-[max(1rem,env(safe-area-inset-bottom))] right-[max(1rem,env(safe-area-inset-right))] z-40 size-14 rounded-full border border-[#6ca58a] bg-[#225640] bg-[linear-gradient(150deg,#36795e,#193e31)] text-2xl shadow-[0_8px_24px_#173c3355] hover:brightness-110 focus-visible:ring-2 focus-visible:ring-[#34765c] focus-visible:ring-offset-2 sm:bottom-6 sm:right-6"
      >
        <span aria-hidden="true">🤖</span>
      </Button>
      <Dialog
        open={open}
        onClose={close}
        keepMounted
        aria-labelledby={titleId}
        maxWidth={false}
        slotProps={{
          backdrop: { sx: { bgcolor: "rgba(10, 24, 18, .23)" } },
          paper: {
            id: dialogId,
            sx: {
              position: "fixed",
              insetInlineEnd: {
                xs: "max(8px, env(safe-area-inset-right))",
                sm: 24,
              },
              bottom: { xs: "max(8px, env(safe-area-inset-bottom))", sm: 24 },
              width: { xs: "calc(100vw - 16px)", sm: 436 },
              height: available
                ? {
                    xs: "min(620px, calc(100dvh - 16px))",
                    sm: "min(640px, calc(100dvh - 48px))",
                  }
                : "auto",
              maxHeight: "none",
              m: 0,
              borderRadius: 4,
              overflow: "hidden",
              border: "1px solid #adc8b9",
              boxShadow: "0 24px 75px rgba(23, 57, 45, .3)",
            },
          },
        }}
      >
        {available ? (
          <AssistantChat
            compact
            open={open}
            titleId={titleId}
            onClose={close}
            onNavigate={close}
          />
        ) : (
          <>
            <header className="flex shrink-0 items-center justify-between gap-2 bg-[#15372c] px-4 py-3 text-white">
              <h2
                id={titleId}
                className="flex items-center gap-2 text-lg font-semibold"
              >
                <span aria-hidden="true">🤖</span>
                {t("AI Assistant Chatbot")}
              </h2>
              <Button
                type="button"
                size="icon"
                variant="ghost"
                aria-label={t("Close chatbot")}
                onClick={close}
                className="text-white hover:bg-white/15 hover:text-white"
              >
                <X size={18} aria-hidden="true" />
              </Button>
            </header>
            <div className="p-4">
              <ChatbotUnavailable />
            </div>
          </>
        )}
      </Dialog>
    </>
  );
}
