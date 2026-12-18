import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import {
  supportApi,
  type CreateSupportTicketPayload,
  type SupportTicketStatus,
} from "@/features/support/api/support-api";
import { extractApiError } from "@/lib/api-client";

export const SUPPORT_QUERY_KEYS = {
  list: (status?: SupportTicketStatus) => ["support", "tickets", status ?? "all"] as const,
  detail: (ticketRef: string) => ["support", "ticket", ticketRef] as const,
};

export function useSupportTickets(status?: SupportTicketStatus) {
  return useQuery({
    queryKey: SUPPORT_QUERY_KEYS.list(status),
    queryFn: () => supportApi.listTickets({ status, limit: 50, offset: 0 }),
  });
}

export function useSupportTicketDetail(ticketRef: string | null) {
  return useQuery({
    queryKey: SUPPORT_QUERY_KEYS.detail(ticketRef ?? ""),
    queryFn: () => supportApi.getTicket(ticketRef!),
    enabled: Boolean(ticketRef),
  });
}

export function useCreateSupportTicket() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateSupportTicketPayload) => supportApi.createTicket(payload),
    onSuccess: (created) => {
      toast.success(`Support ticket ${created.ticket_number} created.`);
      void queryClient.invalidateQueries({ queryKey: ["support", "tickets"] });
    },
    onError: (err) => {
      toast.error(extractApiError(err).message);
    },
  });
}

export function useReplySupportTicket() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ ticketRef, message }: { ticketRef: string; message: string }) =>
      supportApi.replyToTicket(ticketRef, message),
    onSuccess: (updated) => {
      toast.success("Reply sent.");
      void queryClient.invalidateQueries({ queryKey: ["support", "tickets"] });
      void queryClient.invalidateQueries({
        queryKey: SUPPORT_QUERY_KEYS.detail(updated.ticket_number),
      });
    },
    onError: (err) => {
      toast.error(extractApiError(err).message);
    },
  });
}
