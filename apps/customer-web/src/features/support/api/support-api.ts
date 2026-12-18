import { apiClient } from "@/lib/api-client";

export type SupportTicketStatus =
  | "open"
  | "in_progress"
  | "waiting_customer"
  | "escalated"
  | "resolved"
  | "closed";

export type SupportTicketPriority = "low" | "normal" | "high" | "urgent";

export interface SupportTicketMessage {
  id: string;
  ticket_id: string;
  sender_id: string | null;
  sender_role: string;
  body: string;
  created_at: string;
}

export interface SupportTicket {
  id: string;
  ticket_number: string;
  user_id: string;
  assigned_agent_id: string | null;
  order_reference: string | null;
  category: string;
  subject: string;
  description: string;
  status: SupportTicketStatus;
  priority: SupportTicketPriority;
  created_at: string;
  updated_at: string;
  messages: SupportTicketMessage[];
}

export interface SupportTicketListResponse {
  items: SupportTicket[];
  total: number;
  limit: number;
  offset: number;
}

export interface CreateSupportTicketPayload {
  category: string;
  subject: string;
  description: string;
  order_reference?: string | null;
  priority?: SupportTicketPriority;
  idempotency_key?: string | null;
}

export const supportApi = {
  async listTickets(params?: {
    status?: SupportTicketStatus;
    limit?: number;
    offset?: number;
  }): Promise<SupportTicketListResponse> {
    const response = await apiClient.get<SupportTicketListResponse>("/support/tickets", {
      params,
    });
    return response.data;
  },

  async getTicket(ticketRef: string): Promise<SupportTicket> {
    const response = await apiClient.get<SupportTicket>(
      `/support/tickets/${encodeURIComponent(ticketRef)}`,
    );
    return response.data;
  },

  async createTicket(payload: CreateSupportTicketPayload): Promise<SupportTicket> {
    const response = await apiClient.post<SupportTicket>("/support/tickets", payload);
    return response.data;
  },

  async replyToTicket(ticketRef: string, message: string): Promise<SupportTicket> {
    const response = await apiClient.post<SupportTicket>(
      `/support/tickets/${encodeURIComponent(ticketRef)}/replies`,
      { message },
    );
    return response.data;
  },
};
