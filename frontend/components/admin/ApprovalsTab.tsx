"use client";
import { useEffect, useState } from "react";
import { listApprovals, decideApproval } from "@/lib/api";
import type { ApprovalItem } from "@/lib/types";

export default function ApprovalsTab() {
  const [items, setItems] = useState<ApprovalItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [filter, setFilter] = useState<string>("pending");

  const load = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await listApprovals(filter === "all" ? undefined : filter);
      setItems(data);
    } catch (e: any) {
      setError(e?.message || "Failed to load approvals");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [filter]);

  const handleDecision = async (id: number, decision: "approve" | "reject") => {
    setBusyId(id);
    setError(null);
    try {
      await decideApproval(id, decision);
      await load();
    } catch (e: any) {
      setError(e?.message || "Failed to process decision");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div className="flex gap-1">
          {["pending", "approved", "rejected", "all"].map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors ${
                filter === f
                  ? "bg-[var(--accent)] text-[var(--surface)]"
                  : "bg-[var(--surface)] text-[var(--text-muted)] border border-[var(--border)] hover:text-[var(--text)]"
              }`}
            >
              {f.charAt(0).toUpperCase() + f.slice(1)}
            </button>
          ))}
        </div>
        <button onClick={load} className="btn-secondary text-xs">
          Refresh
        </button>
      </div>

      {error && (
        <div className="mb-4 p-3 rounded-md bg-[var(--danger-soft)] text-[var(--danger)] text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex justify-center py-12">
          <div className="w-6 h-6 border-2 border-[var(--accent)] border-t-transparent rounded-full spinner" />
        </div>
      ) : items.length === 0 ? (
        <div className="card p-8 text-center text-sm text-[var(--text-muted)]">
          No approvals found.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((a) => (
            <div key={a.id} className="card p-4">
              <div className="flex items-start justify-between gap-4">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="font-mono text-xs text-[var(--text-muted)]">
                      #{a.id}
                    </span>
                    <span className="font-medium text-sm">{a.order_code}</span>
                    <span className={`badge-${
                      a.status === "pending"
                        ? "warning"
                        : a.status === "approved"
                        ? "success"
                        : "danger"
                    }`}>
                      {a.status}
                    </span>
                  </div>
                  <p className="text-sm text-[var(--text)] break-words">
                    {a.reason}
                  </p>
                  <div className="flex items-center gap-3 mt-2 text-xs text-[var(--text-muted)]">
                    <span>{a.amount_mad} MAD</span>
                    <span>·</span>
                    <span>User {a.user_id}</span>
                    {a.reviewed_by && (
                      <>
                        <span>·</span>
                        <span>Reviewed by {a.reviewed_by}</span>
                      </>
                    )}
                  </div>
                </div>

                {a.status === "pending" && (
                  <div className="flex gap-2 shrink-0">
                    <button
                      onClick={() => handleDecision(a.id, "approve")}
                      disabled={busyId === a.id}
                      className="btn-success text-xs px-3 py-1.5"
                    >
                      {busyId === a.id ? "…" : "Approve"}
                    </button>
                    <button
                      onClick={() => handleDecision(a.id, "reject")}
                      disabled={busyId === a.id}
                      className="btn-danger text-xs px-3 py-1.5"
                    >
                      {busyId === a.id ? "…" : "Reject"}
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
