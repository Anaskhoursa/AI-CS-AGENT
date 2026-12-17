"use client";
import { useState } from "react";
import type { ChatMessage, Citation } from "@/lib/types";
import { cn, formatDate, INTENT_LABELS, statusClass } from "@/lib/utils";

interface Props {
  message: ChatMessage;
  citations?: Citation[];
}

export default function MessageBubble({ message, citations = [] }: Props) {
  const [showCitations, setShowCitations] = useState(false);
  const isUser = message.sender === "user";

  return (
    <div
      className={cn(
        "flex gap-3 animate-fade-in",
        isUser ? "flex-row-reverse" : "flex-row"
      )}
    >
      {/* Avatar */}
      <div
        className={cn(
          "w-8 h-8 rounded-full flex items-center justify-center text-xs font-semibold shrink-0 mt-0.5",
          isUser
            ? "bg-[var(--surface-2)] text-[var(--text)]"
            : "bg-gradient-to-br from-[var(--accent)] to-purple-500 text-white"
        )}
      >
        {isUser ? "U" : "A"}
      </div>

      {/* Bubble */}
      <div className={cn("max-w-[80%] flex flex-col gap-1.5", isUser && "items-end")}>
        <div
          className={cn(
            "px-4 py-2.5 rounded-2xl text-sm leading-relaxed whitespace-pre-wrap break-words",
            isUser
              ? "bg-[var(--accent)] text-white rounded-tr-sm"
              : "bg-[var(--surface)] border border-[var(--border)] text-[var(--text)] rounded-tl-sm"
          )}
        >
          {message.content}
        </div>

        {/* Meta row for assistant messages */}
        {!isUser && (
          <div className="flex flex-wrap items-center gap-2 px-1">
            {message.intent && (
              <span className="badge-neutral">
                {INTENT_LABELS[message.intent] || message.intent}
              </span>
            )}
            {message.language && message.language !== "en" && (
              <span className="badge-neutral uppercase">{message.language}</span>
            )}
            {message.action_status && (
              <span className={statusClass(message.action_status)}>
                {message.action_status.replace(/_/g, " ")}
              </span>
            )}
            {message.pending_approval_id && (
              <span className="badge-warning">
                ⏳ Approval #{message.pending_approval_id}
              </span>
            )}
            {message.escalated_to_human && (
              <span className="badge-danger">🚨 Escalated</span>
            )}
            {citations.length > 0 && (
              <button
                onClick={() => setShowCitations((s) => !s)}
                className="badge-accent cursor-pointer hover:opacity-80 transition-opacity"
              >
                📎 {citations.length} source{citations.length > 1 ? "s" : ""}
              </button>
            )}
          </div>
        )}

        {/* Citations panel */}
        {!isUser && showCitations && citations.length > 0 && (
          <div className="w-full card p-3 space-y-2 animate-fade-in">
            <p className="text-xs font-semibold text-[var(--text-muted)] uppercase tracking-wide">
              Sources
            </p>
            {citations.map((c) => (
              <div
                key={c.citation_id}
                className="text-xs p-2 rounded-lg bg-[var(--surface-2)]"
              >
                <div className="flex items-center gap-2 mb-1">
                  <span className="font-mono font-semibold text-[var(--accent)]">
                    [{c.citation_id}]
                  </span>
                  <span className="text-[var(--text-muted)]">
                    {c.source_file} · p.{c.page_number}
                  </span>
                </div>
                <p className="text-[var(--text)] font-medium">{c.heading}</p>
                <p className="text-[var(--text-muted)]">{c.policy_section}</p>
              </div>
            ))}
          </div>
        )}

        <span className="text-[10px] text-[var(--text-muted)] px-1">
          {formatDate(message.created_at)}
        </span>
      </div>
    </div>
  );
}
