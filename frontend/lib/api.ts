import type {
  LoginResponse,
  TokenClaims,
  ChatMessage,
  ConversationSummary,
  ChatResponse,
  ApprovalItem,
  TicketItem,
  OrderItem,
  AuditLogItem,
} from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const TOKEN_KEY = "atlas_token";
const USER_KEY = "atlas_user";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getUser(): TokenClaims | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function setAuth(res: LoginResponse): void {
  localStorage.setItem(TOKEN_KEY, res.access_token);
  localStorage.setItem(
    USER_KEY,
    JSON.stringify({
      user_id: res.user_id,
      username: res.username,
      role: res.role,
    })
  );
}

export function clearAuth(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function isAdmin(): boolean {
  const u = getUser();
  return u?.role?.toLowerCase() === "admin";
}

class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${API_URL}${path}`, { ...options, headers });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {}
    if (res.status === 401) {
      clearAuth();
    }
    throw new ApiError(detail, res.status);
  }

  if (res.status === 204) return undefined as T;
  return res.json();
}

// ---- Auth ----
export async function login(username: string, password: string): Promise<LoginResponse> {
  return request<LoginResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

// ---- Chat ----
export async function sendChat(
  message: string,
  conversationId?: string | null
): Promise<ChatResponse> {
  return request<ChatResponse>("/chat", {
    method: "POST",
    body: JSON.stringify({
      message,
      conversation_id: conversationId ?? null,
    }),
  });
}

export async function listConversations(limit = 20): Promise<ConversationSummary[]> {
  return request<ConversationSummary[]>(`/chat/conversations?limit=${limit}`);
}

export async function getChatHistory(
  conversationId: string,
  limit = 100
): Promise<ChatMessage[]> {
  return request<ChatMessage[]>(
    `/chat/history/${encodeURIComponent(conversationId)}?limit=${limit}`
  );
}

// ---- Admin ----
export async function adminListApprovals(status?: string): Promise<ApprovalItem[]> {
  const q = status ? `?status=${status}` : "";
  return request<ApprovalItem[]>(`/api/admin/approvals${q}`);
}

export async function adminDecideApproval(
  approvalId: number,
  decision: "approve" | "reject",
  note?: string
): Promise<{ approval: ApprovalItem; order_status: string | null; message: string }> {
  return request(`/api/admin/approvals/${approvalId}/decision`, {
    method: "POST",
    body: JSON.stringify({ decision, note: note || null }),
  });
}

export async function adminListTickets(status?: string): Promise<TicketItem[]> {
  const q = status ? `?status=${status}` : "";
  return request<TicketItem[]>(`/api/admin/tickets${q}`);
}

export async function adminUpdateTicket(
  ticketCode: string,
  status: string,
  resolutionNote?: string
): Promise<TicketItem> {
  return request<TicketItem>(`/api/admin/tickets/${ticketCode}`, {
    method: "PATCH",
    body: JSON.stringify({ status, resolution_note: resolutionNote || null }),
  });
}

export async function adminListOrders(status?: string): Promise<OrderItem[]> {
  const q = status ? `?status=${status}` : "";
  return request<OrderItem[]>(`/api/admin/orders${q}`);
}

export async function adminUpdateOrder(
  orderCode: string,
  payload: { status?: string; city?: string }
): Promise<OrderItem> {
  return request<OrderItem>(`/api/admin/orders/${orderCode}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function adminListAuditLogs(params?: {
  action?: string;
  target_resource?: string;
  limit?: number;
}): Promise<AuditLogItem[]> {
  const search = new URLSearchParams();
  if (params?.action) search.set("action", params.action);
  if (params?.target_resource) search.set("target_resource", params.target_resource);
  if (params?.limit) search.set("limit", String(params.limit));
  const q = search.toString() ? `?${search.toString()}` : "";
  return request<AuditLogItem[]>(`/api/admin/audit-logs${q}`);
}

export async function getAdminStats() {
  return request<{ pending_approvals: number; open_tickets: number; total_orders: number }>("/api/admin/stats");
}

export const listApprovals = adminListApprovals;
export const decideApproval = adminDecideApproval;



