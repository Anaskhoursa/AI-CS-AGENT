"use client";
import type { ConversationSummary } from "@/lib/types";
import { cn, formatDate } from "@/lib/utils";

interface Props {
  conversations: ConversationSummary[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onNew: () => void;
  loading?: boolean;
}

export default function ConversationSidebar({
  conversations,
  activeId,
  onSelect,
  onNew,
  loading,
}: Props) {
  return (
    <aside className="w-72 border-r border-[var(--border)] bg-[var(--surface)] flex flex-col h-full">
      <div className="p-3 border-b border-[var(--border)]">
        <button onClick={onNew} className="btn-primary w-full text-sm">
          <span>＋</span> New Conversation
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {loading && (
          <div className="p-4 text-center text-sm text-[var(--text-muted)]">
            Loading…
          </div>
        )}
        {!loading && conversations.length === 0 && (
          <div className="p-6 text-center">
            <p className="text-sm text-[var(--text-muted)]">
              No conversations yet.
            </p>
            <p className="text-xs text-[var(--text-muted)] mt-1">
              Start a new chat to see it here.
            </p>
          </div>
        )}
        {conversations.map((c) => (
          <button
            key={c.conversation_id}
            onClick={() => onSelect(c.conversation_id)}
            className={cn(
              "w-full text-left px-3 py-2.5 rounded-lg transition-all group",
              activeId === c.conversation_id
                ? "bg-[var(--accent-soft)] border border-[var(--accent)]/30"
                : "hover:bg-[var(--surface-2)] border border-transparent"
            )}
          >
            <div className="flex items-center justify-between gap-2">
              <span
                className={cn(
                  "text-sm font-medium truncate",
                  activeId === c.conversation_id
                    ? "text-[var(--accent)]"
                    : "text-[var(--text)]"
                )}
              >
                {c.conversation_id.slice(0, 8)}…
              </span>
              <span className="text-[10px] text-[var(--text-muted)] shrink-0">
                {c.message_count}
              </span>
            </div>
            <p className="text-xs text-[var(--text-muted)] mt-0.5">
              {formatDate(c.last_message_at)}
            </p>
          </button>
        ))}
      </div>
    </aside>
  );
}
