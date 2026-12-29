export interface TokenClaims {
  user_id: number;
  username: string;
  role: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user_id: number;
  username: string;
  role: string;
}

export interface ChatMessage {
  id: number;
  conversation_id: string;
  user_id: number;
  sender: "user" | "assistant";
  content: string;
  language: string | null;
  intent: string | null;
  action_status: string | null;
  pending_approval_id: number | null;
  escalated_to_human: boolean;
  created_at: string;
}

export interface ConversationSummary {
  conversation_id: string;
  user_id: number;
  last_message_at: string;
  message_count: number;
}

export interface Citation {
  citation_id: string;
  source_file: string;
  policy_section: string;
  heading: string;
  page_number: number;
}

export interface ChatResponse {
  conversation_id: string;
  user_message_id: number;
  assistant_message_id: number;
  intent: {
    intent: string;
    language: string;
    resolution_type?: string;
    confidence?: number;
    order_code?: string | null;
    summary?: string;
  };
  action_status: string | null;
  pending_approval_id: number | null;
  escalated_to_human: boolean;
  citations: Citation[];
  response: string;
}

export interface ApprovalItem {
  id: number;
  order_code: string;
  user_id: number;
  reason: string;
  amount_mad: number;
  status: "pending" | "approved" | "rejected";
  reviewed_by: string | null;
  created_at: string;
}

export interface TicketItem {
  id: number;
  ticket_code: string;
  user_id: number;
  order_code: string | null;
  subject: string;
  description: string;
  status: string;
  created_at: string;
}

export interface OrderItem {
  id: number;
  order_code: string;
  user_id: number;
  item_summary: string;
  amount_mad: number;
  status: "pending" | "shipped" | "delivered" | "refunded";
  city: string;
  created_at: string;
}

export interface AuditLogItem {
  id: number;
  actor_id: string;
  action: string;
  target_resource: string;
  details: string;
  created_at: string;
}

export interface ApprovalItem {
  id: number;
  order_code: string;
  user_id: number;
  reason: string;
  amount_mad: number;
  status: "pending" | "approved" | "rejected";
  reviewed_by: string | null;
  created_at: string;
}
