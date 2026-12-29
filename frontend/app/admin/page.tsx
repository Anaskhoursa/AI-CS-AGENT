"use client";
import { useState, useEffect } from "react";
import AuthGuard from "@/components/AuthGuard";
import AppShell from "@/components/AppShell";
import ApprovalsTab from "@/components/admin/ApprovalsTab";
import TicketsTab from "@/components/admin/TicketsTab";
import OrdersTab from "@/components/admin/OrdersTab";
import AuditTab from "@/components/admin/AuditTab";
import { cn } from "@/lib/utils";
import { getAdminStats } from "@/lib/api";

const TABS = [
  { id: "approvals", label: "Approvals" },
  { id: "tickets", label: "Tickets" },
  { id: "orders", label: "Orders" },
  { id: "audit", label: "Audit" },
] as const;

type TabId = (typeof TABS)[number]["id"];

function AdminWorkspace() {
  const [tab, setTab] = useState<TabId>("approvals");
  const [stats, setStats] = useState<{
    pending_approvals: number;
    open_tickets: number;
    total_orders: number;
  } | null>(null);

  useEffect(() => {
    getAdminStats()
      .then(setStats)
      .catch(() => {});
  }, [tab]);

  return (
    <div className="max-w-6xl mx-auto px-6 py-8">
      <div className="mb-8">
        <h1 className="text-xl font-semibold">Operations</h1>
        <p className="text-sm text-[var(--text-muted)] mt-1">
          Approvals, tickets, orders, and audit trail.
        </p>
      </div>

      {stats && (
        <div className="grid grid-cols-3 gap-4 mb-8">
          <div className="card p-4">
            <div className="text-xs text-[var(--text-muted)] uppercase tracking-wide">
              Pending approvals
            </div>
            <div className="text-2xl font-semibold mt-1">
              {stats.pending_approvals}
            </div>
          </div>
          <div className="card p-4">
            <div className="text-xs text-[var(--text-muted)] uppercase tracking-wide">
              Open tickets
            </div>
            <div className="text-2xl font-semibold mt-1">
              {stats.open_tickets}
            </div>
          </div>
          <div className="card p-4">
            <div className="text-xs text-[var(--text-muted)] uppercase tracking-wide">
              Total orders
            </div>
            <div className="text-2xl font-semibold mt-1">
              {stats.total_orders}
            </div>
          </div>
        </div>
      )}

      <div className="flex gap-1 mb-6 border-b border-[var(--border)]">
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={cn(
              "px-4 py-2.5 text-sm font-medium transition-colors border-b-2 -mb-px",
              tab === t.id
                ? "border-[var(--accent)] text-[var(--text)]"
                : "border-transparent text-[var(--text-muted)] hover:text-[var(--text)]"
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div>
        {tab === "approvals" && <ApprovalsTab />}
        {tab === "tickets" && <TicketsTab />}
        {tab === "orders" && <OrdersTab />}
        {tab === "audit" && <AuditTab />}
      </div>
    </div>
  );
}

export default function AdminPage() {
  return (
    <AuthGuard requireAdmin>
      <AppShell>
        <AdminWorkspace />
      </AppShell>
    </AuthGuard>
  );
}
