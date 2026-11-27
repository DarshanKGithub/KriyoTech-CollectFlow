"use client";
import { useLanguage } from "@/components/language-provider";
import {
    UiBox,
    UiButton,
    UiH1,
    UiH2,
    UiText,
    UiInput,
    UiLabel,
    UiMain,
    UiHeader,
    UiSection,
    UiAlert,
    UiBadge,
} from "@/components/product-ui";
import { showNotice } from "@/components/product-dialogs";
import { useState, useRef, useEffect } from "react";
import { apiFetch } from "@/lib/api";
import {
    Bot,
    Send,
    Mic,
    MicOff,
    Sparkles,
    TrendingUp,
    Shield,
    Fuel,
    Truck,
    DollarSign,
    AlertTriangle,
    Package,
    Clock,
    Users,
    RotateCcw,
    Download,
    RefreshCw,
    Copy,
    CheckCircle,
    XCircle,
} from "lucide-react";

type CopilotMessage = {
    role: "user" | "assistant";
    content: string;
    timestamp: Date;
    data?: any;
    queryType?: string;
    suggestedActions?: string[];
};

type CopilotResponse = {
    answer: string;
    data: any;
    queryType: string;
    confidence: number;
    suggestedActions: string[];
};

export default function AICopilotPage() {
    const { t } = useLanguage();
    const [messages, setMessages] = useState<CopilotMessage[]>([]);
    const [input, setInput] = useState("");
    const [isLoading, setIsLoading] = useState(false);
    const [isListening, setIsListening] = useState(false);
    const [showSuggestions, setShowSuggestions] = useState(true);
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const inputRef = useRef<HTMLTextAreaElement>(null);

    const suggestedQuestions = [
        "Which trucks in Delhi haven't moved for over 48 hours?",
        "Show total freight receivables overdue by more than 45 days",
        "Compare fuel efficiency between Tata and Ashok Leyland trucks on the Mumbai-Bengaluru route",
        "Which drivers have poor safety scores this month?",
        "What are the pending invoice approvals?",
        "Show vehicles due for maintenance",
        "What's our fuel cost per km this month?",
        "Which vehicles have low tire tread?",
        "Show pending driver bonuses",
        "Which routes have highest cost per km?",
    ];

    const quickActions = [
        { label: t("Vehicle Status"), icon: Truck, query: "Show all vehicle statuses" },
        { label: t("Driver Performance"), icon: Users, query: "Show driver performance this month" },
        { label: t("Fuel Efficiency"), icon: Fuel, query: "Show fuel efficiency by vehicle" },
        { label: t("Pending Approvals"), icon: Shield, query: "Show pending approvals" },
        { label: t("Financial Summary"), icon: DollarSign, query: "Show financial summary for last 30 days" },
        { label: t("Incidents"), icon: AlertTriangle, query: "Show recent incidents" },
        { label: t("Inventory Alerts"), icon: Package, query: "Show inventory alerts" },
        { label: t("Fuel Anomalies"), icon: AlertTriangle, query: "Check fuel anomalies for all vehicles" },
    ];

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [messages]);

    useEffect(() => {
        if (isListening) {
            startSpeechRecognition();
        }
    }, [isListening]);

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    };

    async function sendMessage() {
        if (!input.trim() || isLoading) return;

        const userMessage = input.trim();
        setInput("");
        setShowSuggestions(false);

        const newUserMessage: CopilotMessage = {
            role: "user",
            content: userMessage,
            timestamp: new Date(),
        };
        setMessages(prev => [...prev, newUserMessage]);

        setIsLoading(true);
        try {
            const res = await apiFetch("/fleet/ai/copilot", {
                method: "POST",
                body: JSON.stringify({ question: userMessage }),
            });

            if (res.ok) {
                const response: CopilotResponse = await res.json();
                const assistantMessage: CopilotMessage = {
                    role: "assistant",
                    content: response.answer,
                    timestamp: new Date(),
                    data: response.data,
                    queryType: response.queryType,
                    suggestedActions: response.suggestedActions,
                };
                setMessages(prev => [...prev, assistantMessage]);
            } else {
                const errorMessage: CopilotMessage = {
                    role: "assistant",
                    content: t("Sorry, I couldn't process your request. Please try again."),
                    timestamp: new Date(),
                };
                setMessages(prev => [...prev, errorMessage]);
            }
        } catch (error) {
            console.error("Copilot error:", error);
            const errorMessage: CopilotMessage = {
                role: "assistant",
                content: t("An error occurred. Please check your connection and try again."),
                timestamp: new Date(),
            };
            setMessages(prev => [...prev, errorMessage]);
        } finally {
            setIsLoading(false);
        }
    }

    function handleKeyDown(e: React.KeyboardEvent) {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    }

    function sendSuggestedQuestion(question: string) {
        setInput(question);
        sendMessage();
    }

    function copyToClipboard(text: string) {
        navigator.clipboard.writeText(text);
        showNotice(t("Copied to clipboard"));
    }

    function formatTime(date: Date) {
        return date.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
    }

    function renderData(data: any) {
        if (!data) return null;

        // Render different data types
        if (Array.isArray(data)) {
            if (data.length === 0) return <UiText className="text-sm text-slate-500">No data</UiText>;

            // Check if it's a table-like array
            if (data[0] && typeof data[0] === "object") {
                const keys = Object.keys(data[0]);
                return (
                    <UiBox className="mt-2 overflow-x-auto">
                        <UiTable className="w-full min-w-[600px] text-left text-sm">
                            <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                                <UiTableRow>
                                    {keys.map(key => <UiTh key={key} className="px-4 py-3 font-semibold">{key}</UiTh>)}
                                </UiTableRow>
                            </UiTableHead>
                            <UiTableBody>
                                {data.map((row, i) => (
                                    <UiTableRow key={i} className="border-t border-line">
                                        {keys.map(key => (
                                            <UiTd key={key} className="px-4 py-3 text-sm">
                                                {typeof row[key] === "object" ? JSON.stringify(row[key]) : row[key]}
                                            </UiTd>
                                        ))}
                                    </UiTableRow>
                                ))}
                            </UiTableBody>
                        </UiTable>
                    </UiBox>
                );
            }
            return <UiText className="text-sm">{JSON.stringify(data, null, 2)}</UiText>;
        }

        if (typeof data === "object") {
            return (
                <UiBox className="mt-2 overflow-x-auto">
                    <UiTable className="w-full min-w-[600px] text-left text-sm">
                        <UiTableHead className="bg-slate-50 text-xs text-slate-500">
                            <UiTableRow>
                                <UiTh className="px-4 py-3 font-semibold">{t("Key")}</UiTh>
                                <UiTh className="px-4 py-3 font-semibold">{t("Value")}</UiTh>
                            </UiTableRow>
                        </UiTableHead>
                        <UiTableBody>
                            {Object.entries(data).map(([key, value]) => (
                                <UiTableRow key={key} className="border-t border-line">
                                    <UiTd className="px-4 py-3 font-medium text-sm">{key}</UiTd>
                                    <UiTd className="px-4 py-3 text-sm">
                                        {typeof value === "object" ? JSON.stringify(value) : value}
                                    </UiTd>
                                </UiTableRow>
                            ))}
                        </UiTableBody>
                    </UiTable>
                </UiBox>
            );
        }

        return <UiText className="text-sm">{String(data)}</UiText>;
    }

    return (
        <UiMain className="w-full min-w-0 space-y-6 px-5 py-8">
            <UiHeader>
                <UiBox className="flex items-center justify-between">
                    <UiBox>
                        <UiText className="text-xs font-bold uppercase tracking-[.14em] text-forest">{t("Intelligence · AI")}</UiText>
                        <UiH1 className="mt-2 text-2xl font-bold flex items-center gap-2">
                            <Sparkles size={28} className="text-forest" />
                            {t("Operations Copilot")}
                        </UiH1>
                        <UiText className="mt-1 text-sm text-slate-500">{t("Ask anything about your fleet operations in natural language")}</UiText>
                    </UiBox>
                    <UiBox className="flex items-center gap-2">
                        <UiBadge variant="secondary" className="text-xs">
                            <Sparkles size={12} className="inline-block mr-1" />
                            {t("AI Powered")}
                        </UiBadge>
                    </UiBox>
                </UiBox>
            </UiHeader>

            <div className="flex flex-col h-[calc(100vh-280px)]">
                {/* Suggested Questions */}
                {showSuggestions && messages.length === 0 && (
                    <UiSection className="rounded-xl border border-line bg-white p-5 mb-4">
                        <div className="flex items-center justify-between mb-4">
                            <UiH2 className="text-sm font-bold flex items-center gap-2">
                                <Sparkles size={16} className="text-forest" />
                                {t("Suggested Questions")}
                            </UiH2>
                            <UiButton variant="ghost" size="sm" onClick={() => setShowSuggestions(false)}>
                                <XCircle size={16} />
                            </UiButton>
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                            {suggestedQuestions.map((q, i) => (
                                <UiButton
                                    key={i}
                                    variant="outlined"
                                    className="text-left h-auto py-3 px-4 text-sm hover:bg-slate-50"
                                    onClick={() => sendSuggestedQuestion(q)}
                                >
                                    <Sparkles size={14} className="inline-block mr-2 text-forest" />
                                    {q}
                                </UiButton>
                            ))}
                        </div>
                    </UiSection>
                )}

                {/* Quick Actions */}
                {showSuggestions && messages.length === 0 && (
                    <UiSection className="rounded-xl border border-line bg-white p-5 mb-4">
                        <UiH2 className="text-sm font-bold mb-4">{t("Quick Actions")}</UiH2>
                        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-3">
                            {quickActions.map((action, i) => (
                                <UiButton
                                    key={i}
                                    variant="outlined"
                                    className="h-auto py-3 px-4 text-sm justify-start gap-2 hover:bg-slate-50"
                                    onClick={() => sendSuggestedQuestion(action.query)}
                                >
                                    <action.icon size={16} className="text-forest" />
                                    <span>{action.label}</span>
                                </UiButton>
                            ))}
                        </div>
                    </UiSection>
                )}

                {/* Chat Messages */}
                <div className="flex-1 overflow-y-auto space-y-4 pb-4" ref={messagesEndRef}>
                    {messages.length === 0 && !showSuggestions && (
                        <div className="text-center py-12 text-slate-400">
                            <Bot size={48} className="mx-auto mb-4 text-slate-300" />
                            <UiText className="text-sm">{t("Start a conversation by typing a question or clicking a suggestion")}</UiText>
                        </div>
                    )}

                    {messages.map((message, index) => (
                        <div key={index} className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}>
                            <UiBox className={`max-w-[80%] ${message.role === "user" ? "bg-forest text-white" : "bg-slate-50 text-slate-800"} rounded-2xl px-4 py-3 shadow-sm`}>
                                <div className="flex items-start gap-2">
                                    {message.role === "assistant" && <Bot size={18} className="mt-0.5 text-forest flex-shrink-0" />}
                                    {message.role === "user" && <Users size={18} className="mt-0.5 text-forest flex-shrink-0" />}
                                    <div className="flex-1 min-w-0">
                                        <div className="prose prose-sm max-w-none whitespace-pre-wrap">{message.content}</div>
                                        {message.data && (
                                            <div className="mt-3 pt-3 border-t border-slate-200/50">
                                                {renderData(message.data)}
                                            </div>
                                        )}
                                        {message.suggestedActions && message.suggestedActions.length > 0 && (
                                            <div className="mt-3 flex flex-wrap gap-2">
                                                {message.suggestedActions.map((action, i) => (
                                                    <UiButton
                                                        key={i}
                                                        variant="ghost"
                                                        size="sm"
                                                        className="text-xs"
                                                        onClick={() => sendMessage(action)}
                                                    >
                                                        {action}
                                                    </UiButton>
                                                ))}
                                            </div>
                                        )}
                                    </div>
                                </div>
                            </div>
                        )}
                    </div>

                    {isLoading && (
                        <div className="flex justify-start">
                            <UiBox className="bg-slate-50 text-slate-800 rounded-2xl px-4 py-3 shadow-sm animate-pulse">
                                <div className="flex items-center gap-2">
                                    <Bot size={18} className="text-forest" />
                                    <div className="flex gap-1">
                                        <div className="w-2 h-2 bg-forest rounded-full animate-bounce" style={{ animationDelay: "0ms" }} />
                                        <div className="w-2 h-2 bg-forest rounded-full animate-bounce" style={{ animationDelay: "150ms" }} />
                                        <div className="w-2 h-2 bg-forest rounded-full animate-bounce" style={{ animationDelay: "300ms" }} />
                                    </div>
                                </div>
                            </UiBox>
                        </div>
                    )}

                    <div ref={messagesEndRef} />
                </div>

                {/* Input Area */}
                <UiSection className="rounded-xl border border-line bg-white p-4">
                    <div className="flex items-end gap-3">
                        <UiLabel className="flex-1 grid gap-1">
                            <UiInput
                                ref={inputRef}
                                type="textarea"
                                rows={1}
                                maxRows={5}
                                value={input}
                                onChange={e => setInput(e.target.value)}
                                onKeyDown={handleKeyDown}
                                placeholder={t("Ask about vehicles, drivers, trips, fuel, approvals, financials, incidents, inventory...")}
                                className="resize-none rounded-xl border border-line bg-white px-4 py-3 text-sm focus:ring-2 focus:ring-forest"
                                disabled={isLoading}
                            />
                            <div className="flex items-center justify-between pt-1">
                                <div className="flex items-center gap-1">
                                    <UiButton
                                        variant={isListening ? "default" : "ghost"}
                                        size="icon"
                                        onClick={() => setIsListening(!isListening)}
                                        disabled={isLoading}
                                        aria-label={isListening ? t("Stop listening") : t("Start voice input")}
                                    >
                                        {isListening ? <MicOff size={18} /> : <Mic size={18} />}
                                    </UiButton>
                                    <UiButton variant="ghost" size="icon" onClick={() => setShowSuggestions(true)} className="text-slate-400 hover:text-forest">
                                        <Sparkles size={18} />
                                    </UiButton>
                                </div>
                                <UiButton
                                    onClick={sendMessage}
                                    disabled={!input.trim() || isLoading}
                                    className="ml-2 bg-forest text-white hover:bg-forest/90"
                                >
                                    <Send size={18} />
                                </UiButton>
                            </div>
                        </UiLabel>
                    </div>
                </UiSection>
            </div>
        </UiMain>
    );
}

import { useState, useRef, useEffect } from "react";
import { UiIconButton, UiBox, UiTable, UiTableHead, UiTableRow, UiTh, UiTableBody, UiTd } from "@/components/product-ui";