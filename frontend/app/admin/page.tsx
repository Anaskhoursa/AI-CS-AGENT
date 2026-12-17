"use client";
import { useState } from "react";
import AuthGuard from "@/components/AuthGuard";
import AppShell from "@/components/AppShell";
import ApprovalsTab from "@/components/admin/ApprovalsTab";
import TicketsTab from "@/components/admin/TicketsTab";
import OrdersTab from "@/components/admin/OrdersTab";
import AuditTab from "@/components/admin/AuditTab";
import { cn } from "@/lib/utils";

const TABS = [
  { id: "approvals", label: "Approvals", icon: "✅" },
  { id: "tickets", label: "Tickets", icon: "🎫" },
  { id: "orders", label: "Orders", icon: "📦" },
  { id: "audit", label: "Audit Logs", icon: "📜" },
] as const;

type TabId = (typeof TABS)[number]["id"];

function AdminWorkspace() {
  const [tab, setTab] = useState<TabId>("approvals");

  return (
    <div className="max-w-7xl mx-auto px-4 md:px-6 py-6">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-[var(--text)]">Operations Dashboard</h1>
        <p className="text-sm text-[var(--text-muted)] mt-1">
          Review refund approvals, manage tickets, update orders, and audit activity.
        </p>
      </div>

      <div className="flex gap-1 mb-6 border-b border-[var(--border)] overflow-x-auto">
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={cn(
              "px-4 py-2.5 text-sm font-medium whitespace-nowrap transition-all border-b-2 -mb-px flex items-center gap-1.5",
              tab === t.id
                ? "border-[var(--accent)] text-[var(--accent)]"
                : "border-transparent text-[var(--text-muted)] hover:text-[var(--text)]"
            )}
          >
            <span>{t.icon}</span>
            {t.label}
          </button>
        ))}
      </div>

      <div className="animate-fade-in">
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
