"use client";
import { useEffect, useRef, useState, useCallback } from "react";
import AuthGuard from "@/components/AuthGuard";
import AppShell from "@/components/AppShell";
import ConversationSidebar from "@/components/chat/ConversationSidebar";
import MessageBubble from "@/components/chat/MessageBubble";
import TypingIndicator from "@/components/chat/TypingIndicator";
import {
  getChatHistory,
  listConversations,
  sendChat,
} from "@/lib/api";
import type {
  ChatMessage,
  Citation,
  ConversationSummary,
} from "@/lib/types";

function ChatWorkspace() {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConv, setActiveConv] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [citationsByMsg, setCitationsByMsg] = useState<Record<number, Citation[]>>({});
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [loadingConvs, setLoadingConvs] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const scrollRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const refreshConversations = useCallback(async () => {
    try {
      setLoadingConvs(true);
      const data = await listConversations();
      setConversations(data);
    } catch (e: any) {
      if (e?.status !== 401) setError(e?.message || "Failed to load conversations");
    } finally {
      setLoadingConvs(false);
    }
  }, []);

  useEffect(() => {
    refreshConversations();
  }, [refreshConversations]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, sending]);

  const loadConversation = useCallback(async (id: string) => {
    setActiveConv(id);
    setSidebarOpen(false);
    setLoadingHistory(true);
    setError(null);
    try {
      const history = await getChatHistory(id);
      setMessages(history);
      setCitationsByMsg({});
    } catch (e: any) {
      setError(e?.message || "Failed to load history");
    } finally {
      setLoadingHistory(false);
    }
  }, []);

  const handleNewConversation = () => {
    setActiveConv(null);
    setMessages([]);
    setCitationsByMsg({});
    setError(null);
    setSidebarOpen(false);
    textareaRef.current?.focus();
  };

  const handleSend = async () => {
    const text = input.trim();
    if (!text || sending) return;
    setError(null);
    setInput("");
    setSending(true);

    // Optimistic user message
    const optimistic: ChatMessage = {
      id: -Date.now(),
      conversation_id: activeConv || "pending",
      user_id: 0,
      sender: "user",
      content: text,
      language: null,
      intent: null,
      action_status: null,
      pending_approval_id: null,
      escalated_to_human: false,
      created_at: new Date().toISOString(),
    };
    setMessages((m) => [...m, optimistic]);

    try {
      const res = await sendChat(text, activeConv);
      setActiveConv(res.conversation_id);
      setCitationsByMsg((prev) => ({
        ...prev,
        [res.assistant_message_id]: res.citations || [],
      }));

      // Replace optimistic with real IDs by refetching history (clean & reliable)
      const history = await getChatHistory(res.conversation_id);
      setMessages(history);
      refreshConversations();
    } catch (e: any) {
      setError(e?.message || "Failed to send message");
      // Remove optimistic message on failure
      setMessages((m) => m.filter((x) => x.id !== optimistic.id));
    } finally {
      setSending(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="h-[calc(100vh-3.5rem)] flex overflow-hidden">
      {/* Sidebar (desktop) */}
      <div className="hidden md:block h-full">
        <ConversationSidebar
          conversations={conversations}
          activeId={activeConv}
          onSelect={loadConversation}
          onNew={handleNewConversation}
          loading={loadingConvs}
        />
      </div>

      {/* Sidebar (mobile drawer) */}
      {sidebarOpen && (
        <>
          <div
            className="fixed inset-0 bg-black/40 z-40 md:hidden"
            onClick={() => setSidebarOpen(false)}
          />
          <div className="fixed left-0 top-14 bottom-0 z-50 md:hidden animate-slide-in">
            <ConversationSidebar
              conversations={conversations}
              activeId={activeConv}
              onSelect={loadConversation}
              onNew={handleNewConversation}
              loading={loadingConvs}
            />
          </div>
        </>
      )}

      {/* Main chat area */}
      <div className="flex-1 flex flex-col min-w-0">
        <div className="md:hidden px-3 py-2 border-b border-[var(--border)] bg-[var(--surface)]">
          <button
            onClick={() => setSidebarOpen(true)}
            className="btn-secondary text-xs"
          >
            ☰ Conversations
          </button>
        </div>

        <div
          ref={scrollRef}
          className="flex-1 overflow-y-auto px-4 md:px-8 py-6 space-y-5"
        >
          {loadingHistory && (
            <div className="flex justify-center py-8">
              <div className="w-6 h-6 border-2 border-[var(--accent)] border-t-transparent rounded-full spinner" />
            </div>
          )}

          {!loadingHistory && messages.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-center px-4">
              <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-[var(--accent)] to-purple-500 flex items-center justify-center text-3xl mb-4 shadow-lg">
                💬
              </div>
              <h2 className="text-xl font-semibold text-[var(--text)]">
                How can I help you today?
              </h2>
              <p className="text-sm text-[var(--text-muted)] mt-2 max-w-md">
                Ask about orders, returns, refunds, shipping policies, or
                escalate to a human agent. I speak English, French, and Darija.
              </p>
              <div className="flex flex-wrap gap-2 justify-center mt-6">
                {[
                  "Where is my order ORD-1001?",
                  "I want to return a defective product",
                  "What is your refund policy?",
                  "Connect me to a human agent",
                ].map((s) => (
                  <button
                    key={s}
                    onClick={() => setInput(s)}
                    className="text-xs px-3 py-1.5 rounded-full bg-[var(--surface)] border border-[var(--border)] text-[var(--text-muted)] hover:text-[var(--text)] hover:border-[var(--accent)]/40 transition-all"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {!loadingHistory &&
            messages.map((m) => (
              <MessageBubble
                key={m.id}
                message={m}
                citations={
                  m.sender === "assistant" ? citationsByMsg[m.id] : []
                }
              />
            ))}

          {sending && <TypingIndicator />}
        </div>

        {error && (
          <div className="mx-4 md:mx-8 mb-2 p-3 rounded-lg bg-[var(--danger-soft)] text-[var(--danger)] text-sm">
            {error}
          </div>
        )}

        <div className="border-t border-[var(--border)] bg-[var(--surface)] px-4 md:px-8 py-3">
          <div className="max-w-4xl mx-auto flex gap-2 items-end">
            <textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Type your message… (Shift+Enter for new line)"
              rows={1}
              className="input resize-none max-h-32"
              style={{ height: "auto" }}
              onInput={(e) => {
                const t = e.currentTarget;
                t.style.height = "auto";
                t.style.height = Math.min(t.scrollHeight, 128) + "px";
              }}
              disabled={sending}
            />
            <button
              onClick={handleSend}
              disabled={!input.trim() || sending}
              className="btn-primary shrink-0 px-4"
              title="Send"
            >
              {sending ? (
                <span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full spinner" />
              ) : (
                <span>➤</span>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function ChatPage() {
  return (
    <AuthGuard>
      <AppShell>
        <ChatWorkspace />
      </AppShell>
    </AuthGuard>
  );
}
