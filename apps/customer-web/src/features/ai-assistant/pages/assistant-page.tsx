import * as React from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  Bot,
  Loader2,
  MessageSquarePlus,
  Package,
  RotateCcw,
  Send,
  ShoppingBag,
  Sparkles,
  User as UserIcon,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useAiConversation,
  useAiConversations,
  useAiStatus,
  useSendAiMessage,
} from "@/features/ai-assistant/hooks/use-assistant";
import type {
  AiMessage,
  AiOrderReference,
  AiProductRecommendation,
} from "@/features/ai-assistant/types/assistant.types";
import { cn, formatPrice } from "@/lib/utils";

const SUGGESTED_PROMPTS = [
  "Recommend featured products for me",
  "What is the status of my latest order?",
  "How do returns and refunds work?",
];

export function AssistantPage(): React.JSX.Element {
  const [searchParams] = useSearchParams();
  const productId = searchParams.get("productId");
  const orderId = searchParams.get("orderId");

  const { data: aiStatus, isLoading: statusLoading } = useAiStatus();
  const isAvailable = Boolean(aiStatus?.available);

  const { data: conversations = [] } = useAiConversations(isAvailable);
  const [activeConversationId, setActiveConversationId] = React.useState<string | null>(null);
  const { data: conversationDetail } = useAiConversation(activeConversationId);
  const sendMessage = useSendAiMessage();

  const [inputValue, setInputValue] = React.useState("");
  const [localMessages, setLocalMessages] = React.useState<AiMessage[]>([]);
  const [recommendedProducts, setRecommendedProducts] = React.useState<
    AiProductRecommendation[]
  >([]);
  const [referencedOrders, setReferencedOrders] = React.useState<AiOrderReference[]>([]);
  const messagesEndRef = React.useRef<HTMLDivElement | null>(null);

  const displayedMessages = React.useMemo(() => {
    if (conversationDetail?.messages && conversationDetail.messages.length >= localMessages.length) {
      return conversationDetail.messages;
    }
    return localMessages;
  }, [conversationDetail, localMessages]);

  React.useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [displayedMessages.length, sendMessage.isPending]);

  const handleNewChat = (): void => {
    setActiveConversationId(null);
    setLocalMessages([]);
    setRecommendedProducts([]);
    setReferencedOrders([]);
  };

  const handleSelectConversation = (conversationId: string): void => {
    setActiveConversationId(conversationId);
    setLocalMessages([]);
    setRecommendedProducts([]);
    setReferencedOrders([]);
  };

  const submitMessage = async (rawText: string): Promise<void> => {
    const trimmed = rawText.trim();
    if (!trimmed || !isAvailable || sendMessage.isPending) {
      return;
    }

    const optimisticUserMsg: AiMessage = {
      id: `local-${Date.now()}`,
      role: "user",
      content: trimmed,
      created_at: new Date().toISOString(),
    };

    setInputValue("");
    setLocalMessages((prev) => [...prev, optimisticUserMsg]);

    try {
      const response = await sendMessage.mutateAsync({
        message: trimmed,
        conversation_id: activeConversationId,
        product_id: productId,
        order_id: orderId,
      });

      setActiveConversationId(response.conversation_id);
      setLocalMessages((prev) => [...prev, response.message]);
      if (response.recommended_products.length > 0) {
        setRecommendedProducts(response.recommended_products);
      }
      if (response.referenced_orders.length > 0) {
        setReferencedOrders(response.referenced_orders);
      }
    } catch {
      // Error toast is handled by useSendAiMessage
    }
  };

  const handleFormSubmit = (event: React.FormEvent<HTMLFormElement>): void => {
    event.preventDefault();
    void submitMessage(inputValue);
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>): void => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submitMessage(inputValue);
    }
  };

  if (statusLoading) {
    return (
      <div className="mx-auto max-w-5xl space-y-6" aria-label="Loading AI assistant">
        <Skeleton className="h-14 w-full rounded-xl" />
        <Skeleton className="h-96 w-full rounded-xl" />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-5">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary text-primary-foreground">
            <Bot className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-foreground">
              AI Shopping &amp; Support Assistant
            </h1>
            <p className="text-xs text-muted-foreground">
              Contextual assistance for products, orders, returns, and support.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {isAvailable ? (
            <>
              <Badge variant="success" className="gap-1">
                <Sparkles className="h-3 w-3" aria-hidden="true" />
                <span>Connected ({aiStatus?.model ?? "Groq"})</span>
              </Badge>
              <Button type="button" variant="outline" size="sm" onClick={handleNewChat}>
                <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
                <span>New Chat</span>
              </Button>
            </>
          ) : (
            <Badge variant="warning">Backend AI Service Unavailable</Badge>
          )}
        </div>
      </div>

      {productId || orderId ? (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="font-medium text-muted-foreground">Context:</span>
          {productId ? (
            <Badge variant="secondary">
              <Link to={`/products/${productId}`} className="hover:underline">
                Product {productId}
              </Link>
            </Badge>
          ) : null}
          {orderId ? (
            <Badge variant="secondary">
              <Link to={`/account/orders/${orderId}`} className="hover:underline">
                Order {orderId}
              </Link>
            </Badge>
          ) : null}
        </div>
      ) : null}

      {!isAvailable ? (
        <div
          role="status"
          className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-foreground"
        >
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-warning" aria-hidden="true" />
          <div className="space-y-1">
            <p className="font-semibold">AI chat endpoint is not yet enabled on the backend</p>
            <p className="text-xs text-muted-foreground">
              The backend API is not currently configured with an active Groq API key. Live AI responses are disabled rather than simulated. You can use the self-service links below in the meantime.
            </p>
          </div>
        </div>
      ) : null}

      <div className={cn("grid gap-6", isAvailable && conversations.length > 0 && "lg:grid-cols-[240px_1fr]")}>
        {isAvailable && conversations.length > 0 ? (
          <aside aria-label="Recent conversations" className="space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              Recent Chats
            </p>
            <div className="flex gap-1.5 overflow-x-auto pb-2 lg:flex-col lg:overflow-visible lg:pb-0">
              {conversations.map((conv) => (
                <button
                  key={conv.conversation_id}
                  type="button"
                  onClick={() => handleSelectConversation(conv.conversation_id)}
                  className={cn(
                    "shrink-0 rounded-lg border px-3 py-2 text-left text-xs transition-colors lg:w-full",
                    activeConversationId === conv.conversation_id
                      ? "border-accent bg-accent/10 font-semibold text-foreground"
                      : "border-border bg-card text-muted-foreground hover:bg-muted hover:text-foreground",
                  )}
                >
                  <p className="truncate">{conv.title}</p>
                </button>
              ))}
            </div>
          </aside>
        ) : null}

        <Card className="flex min-h-[420px] flex-col justify-between">
          <CardHeader className="border-b border-border pb-4">
            <CardTitle className="text-base">Conversation</CardTitle>
          </CardHeader>

          <CardContent className="flex-1 space-y-4 overflow-y-auto p-4 sm:p-6">
            {!isAvailable ? (
              <div className="flex flex-col items-center justify-center gap-6 py-10 text-center">
                <div className="max-w-md space-y-2">
                  <p className="text-sm font-medium text-foreground">
                    Self-service options available now
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Browse products, check order tracking, or manage returns directly while the AI backend is being connected.
                  </p>
                </div>

                <div className="flex flex-wrap justify-center gap-3">
                  <Button variant="outline" size="sm" asChild>
                    <Link to="/products">
                      <ShoppingBag className="h-4 w-4" aria-hidden="true" />
                      <span>Browse Catalog</span>
                    </Link>
                  </Button>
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
                </div>
              </div>
            ) : displayedMessages.length === 0 ? (
              <div className="flex flex-col items-center justify-center gap-5 py-10 text-center">
                <div className="max-w-md space-y-2">
                  <p className="text-sm font-semibold text-foreground">
                    How can I help you today?
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Ask about products in our catalog, your recent orders, or return policies.
                  </p>
                </div>
                <div className="flex flex-wrap justify-center gap-2">
                  {SUGGESTED_PROMPTS.map((prompt) => (
                    <Button
                      key={prompt}
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={sendMessage.isPending}
                      onClick={() => void submitMessage(prompt)}
                    >
                      {prompt}
                    </Button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-4">
                {displayedMessages.map((msg) => {
                  const isUser = msg.role === "user";
                  return (
                    <div
                      key={msg.id}
                      className={cn(
                        "flex items-start gap-3",
                        isUser ? "justify-end" : "justify-start",
                      )}
                    >
                      {!isUser ? (
                        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground">
                          <Bot className="h-4 w-4" aria-hidden="true" />
                        </span>
                      ) : null}

                      <div
                        className={cn(
                          "max-w-[80%] rounded-2xl px-4 py-2.5 text-sm whitespace-pre-wrap",
                          isUser
                            ? "bg-primary text-primary-foreground"
                            : "border border-border bg-muted/50 text-foreground",
                        )}
                      >
                        {msg.content}
                      </div>

                      {isUser ? (
                        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-muted text-foreground">
                          <UserIcon className="h-4 w-4" aria-hidden="true" />
                        </span>
                      ) : null}
                    </div>
                  );
                })}

                {sendMessage.isPending ? (
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    <span>Thinking...</span>
                  </div>
                ) : null}

                {recommendedProducts.length > 0 ? (
                  <div className="space-y-2 border-t border-border pt-4">
                    <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                      Catalog Matches
                    </p>
                    <div className="grid gap-2 sm:grid-cols-2">
                      {recommendedProducts.map((prod) => (
                        <Link
                          key={prod.id}
                          to={`/products/${prod.id}`}
                          className="flex items-center justify-between rounded-lg border border-border bg-card p-3 text-xs transition-colors hover:border-accent"
                        >
                          <div className="min-w-0 pr-2">
                            <p className="truncate font-semibold text-foreground">{prod.name}</p>
                            {prod.brand ? (
                              <p className="text-muted-foreground">{prod.brand}</p>
                            ) : null}
                          </div>
                          <span className="shrink-0 font-bold text-foreground">
                            {formatPrice(prod.sale_price ?? prod.base_price, prod.currency)}
                          </span>
                        </Link>
                      ))}
                    </div>
                  </div>
                ) : null}

                {referencedOrders.length > 0 ? (
                  <div className="space-y-2 border-t border-border pt-4">
                    <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                      Your Recent Orders
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {referencedOrders.map((ord) => (
                        <Button key={ord.id} variant="outline" size="sm" asChild>
                          <Link to={`/account/orders/${ord.id}`}>
                            <Package className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>
                              {ord.order_number} ({ord.status})
                            </span>
                          </Link>
                        </Button>
                      ))}
                    </div>
                  </div>
                ) : null}

                <div ref={messagesEndRef} />
              </div>
            )}
          </CardContent>

          <div className="border-t border-border p-4">
            <form
              onSubmit={handleFormSubmit}
              className="flex flex-col gap-2 sm:flex-row sm:items-end"
            >
              <div className="flex-1">
                <label htmlFor="assistant-message-input" className="sr-only">
                  Message the AI assistant
                </label>
                <textarea
                  id="assistant-message-input"
                  rows={2}
                  disabled={!isAvailable || sendMessage.isPending}
                  aria-disabled={!isAvailable || sendMessage.isPending}
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder={
                    isAvailable
                      ? "Ask about products, orders, or returns... (Enter to send)"
                      : "AI chat is unavailable until the backend AI endpoint is connected..."
                  }
                  className={cn(
                    "w-full resize-none rounded-md border border-input px-3 py-2 text-sm focus-visible:border-accent",
                    isAvailable
                      ? "bg-card text-foreground placeholder:text-muted-foreground"
                      : "bg-muted/60 text-muted-foreground cursor-not-allowed",
                  )}
                />
              </div>
              <Button
                type="submit"
                disabled={!isAvailable || !inputValue.trim() || sendMessage.isPending}
                aria-label={isAvailable ? "Send message" : "Send message (unavailable)"}
                className="shrink-0"
              >
                <Send className="h-4 w-4" aria-hidden="true" />
                <span>Send</span>
              </Button>
            </form>
          </div>
        </Card>
      </div>
    </div>
  );
}
