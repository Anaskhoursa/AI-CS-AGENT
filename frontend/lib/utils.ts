export function formatDate(iso: string): string {
  const d = new Date(iso);
  const now = new Date();
  const diffMs = now.getTime() - d.getTime();
  const diffMin = Math.floor(diffMs / 60000);
  if (diffMin < 1) return "just now";
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffH = Math.floor(diffMin / 60);
  if (diffH < 24) return `${diffH}h ago`;
  const diffD = Math.floor(diffH / 24);
  if (diffD < 7) return `${diffD}d ago`;
  return d.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: d.getFullYear() !== now.getFullYear() ? "numeric" : undefined,
  });
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatMAD(amount: number): string {
  return `${amount.toLocaleString(undefined, { minimumFractionDigits: 0, maximumFractionDigits: 2 })} MAD`;
}

export function cn(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(" ");
}

export const STATUS_STYLES: Record<string, string> = {
  pending: "badge-warning",
  shipped: "badge-accent",
  delivered: "badge-success",
  refunded: "badge-neutral",
  approved: "badge-success",
  rejected: "badge-danger",
  open: "badge-accent",
  in_progress: "badge-warning",
  escalated: "badge-danger",
  resolved: "badge-success",
  closed: "badge-neutral",
};

export function statusClass(status: string): string {
  return STATUS_STYLES[status] || "badge-neutral";
}

export const INTENT_LABELS: Record<string, string> = {
  general_info: "General Info",
  order_tracking: "Order Tracking",
  return_refund_request: "Return / Refund",
  product_complaint: "Product Complaint",
  create_ticket: "Ticket Created",
  human_escalation: "Human Escalation",
  unknown_unsupported: "Unsupported",
};
