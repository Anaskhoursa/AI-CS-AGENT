"use client";
import { useEffect, useState } from "react";
import { adminDecideApproval, adminListApprovals } from "@/lib/api";
import type { ApprovalItem } from "@/lib/types";
import { formatMAD, statusClass, formatDateTime } from "@/lib/utils";

export default function ApprovalsTab() {
  const [items, setItems] = useState<ApprovalItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<string>("pending");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await adminListApprovals(filter || undefined);
      setItems(data);
    } catch (e: any) {
      setError(e?.message || "Failed to load approvals");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filter]);

  const decide = async (id: number, decision: "approve" | "reject") => {
    const note = decision === "reject" ? prompt("Rejection reason (optional):") || undefined : undefined;
    setBusyId(id);
    try {
      await adminDecideApproval(id, decision, note);
      await load();
    } catch (e: any) {
      setError(e?.message || "Action failed");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div>
      <div className="flex items-center gap-2 mb-4">
        {["pending", "approved", "rejected", ""].map((f) => (
          <button
            key={f || "all"}
            onClick={() => setFilter(f)}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
              filter === f
                ? "bg-[var(--accent)] text-white"
                : "bg-[var(--surface-2)] text-[var(--text-muted)] hover:text-[var(--text)]"
            }`}
          >
            {f || "All"}
          </button>
        ))}
      </div>

      {error && (
        <div className="mb-4 p-3 rounded-lg bg-[var(--danger-soft)] text-[var(--danger)] text-sm">
          {error}
        </div>
      )}

      {loading && (
        <div className="flex justify-center py-12">
          <div className="w-6 h-6 border-2 border-[var(--accent)] border-t-transparent rounded-full spinner" />
        </div>
      )}

      {!loading && items.length === 0 && (
        <div className="card p-10 text-center">
          <p className="text-sm text-[var(--text-muted)]">No approvals found.</p>
        </div>
      )}

      <div className="grid gap-3">
        {items.map((a) => (
          <div key={a.id} className="card p-4 card-hover animate-fade-in">
            <div className="flex items-start justify-between gap-4">
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-1">
                  <span className="font-mono text-xs text-[var(--accent)] font-semibold">
                    #{a.id}
                  </span>
                  <span className="font-semibold text-[var(--text)]">
                    {a.order_code}
                  </span>
                  <span className={statusClass(a.status)}>{a.status}</span>
                </div>
                <p className="text-sm text-[var(--text)] mb-1">{a.reason}</p>
                <div className="flex flex-wrap items-center gap-3 text-xs text-[var(--text-muted)]">
                  <span>User #{a.user_id}</span>
                  <span className="font-semibold text-[var(--text)]">
                    {formatMAD(a.amount_mad)}
                  </span>
                  <span>{formatDateTime(a.created_at)}</span>
                </div>
              </div>
              {a.status === "pending" && (
                <div className="flex gap-2 shrink-0">
                  <button
                    onClick={() => decide(a.id, "approve")}
                    disabled={busyId === a.id}
                    className="btn-success text-xs px-3 py-1.5"
                  >
                    ✓ Approve
                  </button>
                  <button
                    onClick={() => decide(a.id, "reject")}
                    disabled={busyId === a.id}
                    className="btn-danger text-xs px-3 py-1.5"
                  >
                    ✕ Reject
                  </button>
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
