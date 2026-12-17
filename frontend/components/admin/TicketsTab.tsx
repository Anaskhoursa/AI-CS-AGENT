"use client";
import { useEffect, useState } from "react";
import { adminListTickets, adminUpdateTicket } from "@/lib/api";
import type { TicketItem } from "@/lib/types";
import { formatDateTime, statusClass } from "@/lib/utils";

const STATUSES = ["open", "in_progress", "escalated", "resolved", "closed"];

export default function TicketsTab() {
  const [items, setItems] = useState<TicketItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyCode, setBusyCode] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await adminListTickets());
    } catch (e: any) {
      setError(e?.message || "Failed to load tickets");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const changeStatus = async (code: string, status: string) => {
    setBusyCode(code);
    try {
      await adminUpdateTicket(code, status);
      await load();
    } catch (e: any) {
      setError(e?.message || "Update failed");
    } finally {
      setBusyCode(null);
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center py-12">
        <div className="w-6 h-6 border-2 border-[var(--accent)] border-t-transparent rounded-full spinner" />
      </div>
    );
  }

  return (
    <div>
      {error && (
        <div className="mb-4 p-3 rounded-lg bg-[var(--danger-soft)] text-[var(--danger)] text-sm">
          {error}
        </div>
      )}
      {items.length === 0 && (
        <div className="card p-10 text-center">
          <p className="text-sm text-[var(--text-muted)]">No tickets found.</p>
        </div>
      )}
      <div className="grid gap-3">
        {items.map((t) => (
          <div key={t.ticket_code} className="card p-4 card-hover animate-fade-in">
            <div className="flex items-start justify-between gap-4">
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-1.5 flex-wrap">
                  <span className="font-mono text-xs text-[var(--accent)] font-semibold">
                    {t.ticket_code}
                  </span>
                  <span className={statusClass(t.status)}>{t.status}</span>
                  {t.order_code && (
                    <span className="badge-neutral">{t.order_code}</span>
                  )}
                </div>
                <p className="font-medium text-[var(--text)] mb-1">
                  {t.subject}
                </p>
                <div className="flex items-center gap-3 text-xs text-[var(--text-muted)]">
                  <span>User #{t.user_id}</span>
                  <span>{formatDateTime(t.created_at)}</span>
                </div>

                <button
                  onClick={() =>
                    setExpanded(expanded === t.ticket_code ? null : t.ticket_code)
                  }
                  className="text-xs text-[var(--accent)] mt-2 hover:underline"
                >
                  {expanded === t.ticket_code ? "Hide details" : "Show details"}
                </button>
                {expanded === t.ticket_code && (
                  <p className="text-sm text-[var(--text-muted)] mt-2 p-3 rounded-lg bg-[var(--surface-2)] whitespace-pre-wrap animate-fade-in">
                    {t.description}
                  </p>
                )}
              </div>
              <div className="shrink-0">
                <select
                  value={t.status}
                  onChange={(e) => changeStatus(t.ticket_code, e.target.value)}
                  disabled={busyCode === t.ticket_code}
                  className="input text-xs py-1.5 pr-8 min-w-[130px]"
                >
                  {STATUSES.map((s) => (
                    <option key={s} value={s}>
                      {s.replace(/_/g, " ")}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
