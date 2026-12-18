import * as React from "react";
import { Link } from "react-router-dom";
import {
  LifeBuoy,
  MessageSquare,
  Package,
  Plus,
  RotateCcw,
  Send,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type {
  SupportTicket,
  SupportTicketPriority,
  SupportTicketStatus,
} from "@/features/support/api/support-api";
import {
  useCreateSupportTicket,
  useReplySupportTicket,
  useSupportTicketDetail,
  useSupportTickets,
} from "@/features/support/hooks/use-support";

const STATUS_BADGE_MAP: Record<SupportTicketStatus, { label: string; className: string }> = {
  open: { label: "Open", className: "bg-blue-100 text-blue-800 border-blue-200" },
  in_progress: { label: "In Progress", className: "bg-indigo-100 text-indigo-800 border-indigo-200" },
  waiting_customer: { label: "Awaiting Reply", className: "bg-amber-100 text-amber-800 border-amber-200" },
  escalated: { label: "Escalated", className: "bg-rose-100 text-rose-800 border-rose-200" },
  resolved: { label: "Resolved", className: "bg-emerald-100 text-emerald-800 border-emerald-200" },
  closed: { label: "Closed", className: "bg-slate-100 text-slate-700 border-slate-200" },
};

export function SupportPage(): React.JSX.Element {
  const [statusFilter, setStatusFilter] = React.useState<SupportTicketStatus | undefined>(
    undefined,
  );
  const [selectedTicketNumber, setSelectedTicketNumber] = React.useState<string | null>(null);
  const [isFormOpen, setIsFormOpen] = React.useState(false);

  const [category, setCategory] = React.useState("order_issue");
  const [priority, setPriority] = React.useState<SupportTicketPriority>("normal");
  const [orderReference, setOrderReference] = React.useState("");
  const [subject, setSubject] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [replyText, setReplyText] = React.useState("");
  const [formError, setFormError] = React.useState<string | null>(null);

  const ticketsQuery = useSupportTickets(statusFilter);
  const detailQuery = useSupportTicketDetail(selectedTicketNumber);
  const createMutation = useCreateSupportTicket();
  const replyMutation = useReplySupportTicket();

  const tickets = ticketsQuery.data?.items ?? [];
  const activeTicket: SupportTicket | undefined =
    detailQuery.data ?? tickets.find((t) => t.ticket_number === selectedTicketNumber);

  React.useEffect(() => {
    if (!selectedTicketNumber && tickets.length > 0) {
      setSelectedTicketNumber(tickets[0].ticket_number);
    }
  }, [selectedTicketNumber, tickets]);

  async function handleCreateSubmit(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setFormError(null);
    if (subject.trim().length < 3) {
      setFormError("Please enter a subject of at least 3 characters.");
      return;
    }
    if (description.trim().length < 5) {
      setFormError("Please provide a description of at least 5 characters.");
      return;
    }

    const created = await createMutation.mutateAsync({
      category,
      priority,
      order_reference: orderReference.trim() || null,
      subject: subject.trim(),
      description: description.trim(),
      idempotency_key:
        typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
          ? crypto.randomUUID()
          : undefined,
    });
    setSubject("");
    setDescription("");
    setOrderReference("");
    setIsFormOpen(false);
    setSelectedTicketNumber(created.ticket_number);
  }

  async function handleReplySubmit(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    if (!activeTicket || !replyText.trim()) return;
    await replyMutation.mutateAsync({
      ticketRef: activeTicket.ticket_number,
      message: replyText.trim(),
    });
    setReplyText("");
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Support Tickets
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            View and manage customer support requests.
          </p>
        </div>

        <Button
          type="button"
          size="sm"
          onClick={() => setIsFormOpen((prev) => !prev)}
        >
          {isFormOpen ? (
            <>
              <X className="h-4 w-4" aria-hidden="true" />
              <span>Cancel</span>
            </>
          ) : (
            <>
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>New Ticket</span>
            </>
          )}
        </Button>
      </div>

      {isFormOpen ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Open a Support Ticket</CardTitle>
            <CardDescription>
              Describe your issue and our support team or AI supervisor will follow up.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreateSubmit} className="space-y-4">
              {formError ? (
                <p role="alert" className="text-sm font-medium text-destructive">
                  {formError}
                </p>
              ) : null}

              <div className="grid gap-4 sm:grid-cols-3">
                <label className="space-y-1 text-sm">
                  <span className="font-medium">Category</span>
                  <select
                    aria-label="Category"
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  >
                    <option value="order_issue">Order Issue</option>
                    <option value="shipping">Shipping &amp; Delivery</option>
                    <option value="return_refund">Returns &amp; Refunds</option>
                    <option value="product_question">Product Question</option>
                    <option value="billing">Billing &amp; Payment</option>
                    <option value="other">Other</option>
                  </select>
                </label>

                <label className="space-y-1 text-sm">
                  <span className="font-medium">Priority</span>
                  <select
                    aria-label="Priority"
                    value={priority}
                    onChange={(e) => setPriority(e.target.value as SupportTicketPriority)}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  >
                    <option value="low">Low</option>
                    <option value="normal">Normal</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </select>
                </label>

                <label className="space-y-1 text-sm">
                  <span className="font-medium">Order Reference (Optional)</span>
                  <input
                    type="text"
                    aria-label="Order Reference"
                    placeholder="e.g. ORD-2026-1001"
                    value={orderReference}
                    onChange={(e) => setOrderReference(e.target.value)}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  />
                </label>
              </div>

              <label className="block space-y-1 text-sm">
                <span className="font-medium">Subject</span>
                <input
                  type="text"
                  aria-label="Subject"
                  placeholder="Brief summary of your issue"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                />
              </label>

              <label className="block space-y-1 text-sm">
                <span className="font-medium">Description</span>
                <textarea
                  rows={4}
                  aria-label="Description"
                  placeholder="Include any helpful details..."
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                />
              </label>

              <div className="flex justify-end gap-2">
                <Button type="button" variant="outline" onClick={() => setIsFormOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={createMutation.isPending}>
                  {createMutation.isPending ? "Submitting..." : "Submit Ticket"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        {(
          [
            { value: undefined, label: "All" },
            { value: "open", label: "Open" },
            { value: "in_progress", label: "In Progress" },
            { value: "waiting_customer", label: "Awaiting Reply" },
            { value: "escalated", label: "Escalated" },
            { value: "resolved", label: "Resolved" },
            { value: "closed", label: "Closed" },
          ] as const
        ).map((tab) => (
          <Button
            key={tab.label}
            type="button"
            size="sm"
            variant={statusFilter === tab.value ? "default" : "outline"}
            onClick={() => setStatusFilter(tab.value)}
          >
            {tab.label}
          </Button>
        ))}
      </div>

      {ticketsQuery.isLoading ? (
        <Card>
          <CardContent className="py-8 text-center text-sm text-muted-foreground">
            Loading support tickets...
          </CardContent>
        </Card>
      ) : ticketsQuery.isError ? (
        <Card>
          <CardContent className="flex items-center justify-between py-6 text-sm">
            <span className="text-destructive">Failed to load support tickets.</span>
            <Button type="button" variant="outline" size="sm" onClick={() => void ticketsQuery.refetch()}>
              Retry
            </Button>
          </CardContent>
        </Card>
      ) : tickets.length === 0 ? (
        <Card>
          <CardContent className="py-8 text-center text-sm text-muted-foreground">
            You have no support tickets matching this filter. Click{" "}
            <span className="font-medium text-foreground">New Ticket</span> to open a request.
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="space-y-3 lg:col-span-2">
            {tickets.map((ticket) => {
              const badge = STATUS_BADGE_MAP[ticket.status] ?? STATUS_BADGE_MAP.open;
              const isSelected = activeTicket?.ticket_number === ticket.ticket_number;
              return (
                <button
                  key={ticket.id}
                  type="button"
                  onClick={() => setSelectedTicketNumber(ticket.ticket_number)}
                  className={`w-full rounded-xl border p-4 text-left transition ${
                    isSelected
                      ? "border-primary bg-primary/5 ring-1 ring-primary"
                      : "border-border bg-card hover:border-primary/40"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold text-muted-foreground">
                      {ticket.ticket_number}
                    </span>
                    <Badge variant="outline" className={badge.className}>
                      {badge.label}
                    </Badge>
                  </div>
                  <p className="mt-1.5 font-semibold text-foreground">{ticket.subject}</p>
                  <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
                    {ticket.description}
                  </p>
                </button>
              );
            })}
          </div>

          <div className="lg:col-span-3">
            {activeTicket ? (
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="font-mono text-xs text-muted-foreground">
                        {activeTicket.ticket_number}
                        {activeTicket.order_reference
                          ? ` • Order ${activeTicket.order_reference}`
                          : ""}
                      </p>
                      <CardTitle className="mt-1 text-lg">{activeTicket.subject}</CardTitle>
                    </div>
                    <Badge
                      variant="outline"
                      className={
                        (STATUS_BADGE_MAP[activeTicket.status] ?? STATUS_BADGE_MAP.open)
                          .className
                      }
                    >
                      {(STATUS_BADGE_MAP[activeTicket.status] ?? STATUS_BADGE_MAP.open).label}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-3 rounded-lg bg-muted/40 p-4">
                    {(activeTicket.messages.length > 0
                      ? activeTicket.messages
                      : [
                          {
                            id: activeTicket.id,
                            ticket_id: activeTicket.id,
                            sender_id: activeTicket.user_id,
                            sender_role: "customer",
                            body: activeTicket.description,
                            created_at: activeTicket.created_at,
                          },
                        ]
                    ).map((msg) => (
                      <div
                        key={msg.id}
                        className={`rounded-lg border p-3 text-sm ${
                          msg.sender_role === "customer"
                            ? "border-border bg-background"
                            : "border-primary/20 bg-primary/5"
                        }`}
                      >
                        <div className="mb-1 flex items-center justify-between text-xs text-muted-foreground">
                          <span className="font-medium capitalize">
                            {msg.sender_role.replace("_", " ")}
                          </span>
                          <span>{new Date(msg.created_at).toLocaleString()}</span>
                        </div>
                        <p className="whitespace-pre-wrap text-foreground">{msg.body}</p>
                      </div>
                    ))}
                  </div>

                  {activeTicket.status === "closed" ? (
                    <p className="text-xs text-muted-foreground">
                      This ticket is closed and no longer accepts replies.
                    </p>
                  ) : (
                    <form onSubmit={handleReplySubmit} className="space-y-2">
                      <label className="block text-sm font-medium">
                        Add a Reply
                        <textarea
                          rows={3}
                          aria-label="Reply message"
                          placeholder="Write your reply..."
                          value={replyText}
                          onChange={(e) => setReplyText(e.target.value)}
                          className="mt-1 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                        />
                      </label>
                      <div className="flex justify-end">
                        <Button
                          type="submit"
                          size="sm"
                          disabled={replyMutation.isPending || !replyText.trim()}
                        >
                          <Send className="h-4 w-4" aria-hidden="true" />
                          <span>{replyMutation.isPending ? "Sending..." : "Send Reply"}</span>
                        </Button>
                      </div>
                    </form>
                  )}
                </CardContent>
              </Card>
            ) : (
              <Card>
                <CardContent className="flex items-center gap-2 py-8 text-sm text-muted-foreground">
                  <MessageSquare className="h-4 w-4" aria-hidden="true" />
                  <span>Select a ticket to view its conversation history.</span>
                </CardContent>
              </Card>
            )}
          </div>
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <LifeBuoy className="h-5 w-5 text-accent" aria-hidden="true" />
            <span>Self-Service Support Options</span>
          </CardTitle>
          <CardDescription>
            Track orders, request returns, or check refund status directly from your account.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          <Button variant="outline" size="sm" asChild>
            <Link to="/account/orders">
              <Package className="h-4 w-4" aria-hidden="true" />
              <span>Order History &amp; Tracking</span>
            </Link>
          </Button>
          <Button variant="outline" size="sm" asChild>
            <Link to="/account/returns">
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
              <span>Returns &amp; Refunds</span>
            </Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
