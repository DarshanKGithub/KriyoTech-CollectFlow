"use client";

import { useContext } from "react";
import { AssistantChat, ChatbotUnavailable } from "@/components/assistant-chat";
import { useLanguage } from "@/components/language-provider";
import { WorkspaceAccessContext } from "@/components/workspace-access-context";
import { canUseChatbot } from "@/lib/navigation-access";

export default function AssistantChatPage() {
  const access = useContext(WorkspaceAccessContext);
  const { t } = useLanguage();

  if (!access) return null;
  return (
    <main className="min-w-0 flex-1 bg-[#edf3ee] px-2 py-3 sm:px-6 sm:py-5 lg:px-8">
      {canUseChatbot(access) ? (
        <AssistantChat />
      ) : (
        <div className="mx-auto max-w-4xl space-y-4">
          <h1 className="text-2xl font-semibold">
            {t("AI Assistant Chatbot")}
          </h1>
          <ChatbotUnavailable />
        </div>
      )}
    </main>
  );
}
