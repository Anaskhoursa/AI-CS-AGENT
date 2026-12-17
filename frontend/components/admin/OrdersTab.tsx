"use client";
import { useEffect, useState } from "react";
import { adminListOrders, adminUpdateOrder } from "@/lib/api";
import type { OrderItem } from "@/lib/types";
import { formatMAD, formatDateTime, statusClass } from "@/lib/utils";

const STATUSES = ["pending", "shipped", "delivered", "refunded"];

export default function OrdersTab() {
  const [items, setItems] = useState<OrderItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyCode, setBusyCode] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await adminListOrders());
    } catch (e: any) {
      setError(e?.message || "Failed to load orders");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const updateStatus = async (code: string, status: string) => {
    setBusyCode(code);
    try {
      await adminUpdateOrder(code, { status });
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
      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-[var(--surface-2)] border-b border-[var(--border)]">
              <tr>
                <th className="text-left px-4 py-3 font-medium text-[var(--text-muted)] text-xs uppercase tracking-wide">
                  Order
                </th>
                <th className="text-left px-4 py-3 font-medium text-[var(--text-muted)] text-xs uppercase tracking-wide">
                  Item
                </th>
                <th className="text-left px-4 py-3 font-medium text-[var(--text-muted)] text-xs uppercase tracking-wide">
                  City
                </th>
                <th className="text-right px-4 py-3 font-medium text-[var(--text-muted)] text-xs uppercase tracking-wide">
                  Amount
                </th>
                <th className="text-left px-4 py-3 font-medium text-[var(--text-muted)] text-xs uppercase tracking-wide">
                  Status
                </th>
                <th className="text-left px-4 py-3 font-medium text-[var(--text-muted)] text-xs uppercase tracking-wide">
                  Created
                </th>
              </tr>
            </thead>
            <tbody>
              {items.map((o) => (
                <tr
                  key={o.order_code}
                  className="border-b border-[var(--border)] last:border-0 hover:bg-[var(--surface-2)]/50 transition-colors"
                >
                  <td className="px-4 py-3">
                    <span className="font-mono text-xs font-semibold text-[var(--accent)]">
                      {o.order_code}
                    </span>
                    <div className="text-xs text-[var(--text-muted)]">
                      User #{o.user_id}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-[var(--text)]">{o.item_summary}</td>
                  <td className="px-4 py-3 text-[var(--text-muted)]">{o.city}</td>
                  <td className="px-4 py-3 text-right font-semibold text-[var(--text)]">
                    {formatMAD(o.amount_mad)}
                  </td>
                  <td className="px-4 py-3">
                    <select
                      value={o.status}
                      onChange={(e) => updateStatus(o.order_code, e.target.value)}
                      disabled={busyCode === o.order_code}
                      className="input text-xs py-1 px-2 pr-7 min-w-[110px]"
                    >
                      {STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="px-4 py-3 text-xs text-[var(--text-muted)]">
                    {formatDateTime(o.created_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {items.length === 0 && (
          <div className="p-10 text-center text-sm text-[var(--text-muted)]">
            No orders found.
          </div>
        )}
      </div>
    </div>
  );
}
