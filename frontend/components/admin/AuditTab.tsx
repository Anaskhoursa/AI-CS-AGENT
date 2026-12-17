"use client";
import { useEffect, useState } from "react";
import { adminListAuditLogs } from "@/lib/api";
import type { AuditLogItem } from "@/lib/types";
import { formatDateTime } from "@/lib/utils";

export default function AuditTab() {
  const [items, setItems] = useState<AuditLogItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [action, setAction] = useState("");
  const [search, setSearch] = useState("");

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await adminListAuditLogs({
        action: action || undefined,
        target_resource: search || undefined,
        limit: 200,
      });
      setItems(data);
    } catch (e: any) {
      setError(e?.message || "Failed to load audit logs");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [action, search]);

  return (
    <div>
      <div className="flex flex-wrap gap-2 mb-4">
        <input
          value={action}
          onChange={(e) => setAction(e.target.value)}
          placeholder="Filter by action (e.g. login_failed)"
          className="input text-sm flex-1 min-w-[200px]"
        />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Filter by resource (e.g. ORD-1001)"
          className="input text-sm flex-1 min-w-[200px]"
        />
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
          <p className="text-sm text-[var(--text-muted)]">No audit logs found.</p>
        </div>
      )}

      <div className="card overflow-hidden">
        {!loading && items.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-[var(--surface-2)] border-b border-[var(--border)]">
                <tr>
                  <th className="text-left px-4 py-3 font-medium text-[var(--text-muted)] text-xs uppercase tracking-wide">
                    Time
                  </th>
                  <th className="text-left px-4 py-3 font-medium text-[var(--text-muted)] text-xs uppercase tracking-wide">
                    Actor
                  </th>
                  <th className="text-left px-4 py-3 font-medium text-[var(--text-muted)] text-xs uppercase tracking-wide">
                    Action
                  </th>
                  <th className="text-left px-4 py-3 font-medium text-[var(--text-muted)] text-xs uppercase tracking-wide">
                    Resource
                  </th>
                  <th className="text-left px-4 py-3 font-medium text-[var(--text-muted)] text-xs uppercase tracking-wide">
                    Details
                  </th>
                </tr>
              </thead>
              <tbody>
                {items.map((l) => (
                  <tr
                    key={l.id}
                    className="border-b border-[var(--border)] last:border-0 hover:bg-[var(--surface-2)]/50"
                  >
                    <td className="px-4 py-2.5 text-xs text-[var(--text-muted)] whitespace-nowrap">
                      {formatDateTime(l.created_at)}
                    </td>
                    <td className="px-4 py-2.5 text-xs font-mono text-[var(--text)]">
                      {l.actor_id}
                    </td>
                    <td className="px-4 py-2.5">
                      <span className="badge-accent text-[10px]">{l.action}</span>
                    </td>
                    <td className="px-4 py-2.5 text-xs font-mono text-[var(--text-muted)]">
                      {l.target_resource}
                    </td>
                    <td className="px-4 py-2.5 text-xs text-[var(--text-muted)] max-w-md">
                      {l.details}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
