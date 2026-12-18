export interface AiStatusResponse {
  available: boolean;
  model: string | null;
}

export interface AiMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export interface AiProductRecommendation {
  id: string;
  name: string;
  brand: string | null;
  base_price: string;
  sale_price: string | null;
  currency: string;
}

export interface AiOrderReference {
  id: string;
  order_number: string;
  status: string;
  payment_status: string;
  total_amount: string;
  currency: string;
}

export interface AiChatRequest {
  message: string;
  conversation_id?: string | null;
  product_id?: string | null;
  order_id?: string | null;
}

export interface AiChatResponse {
  conversation_id: string;
  message: AiMessage;
  recommended_products: AiProductRecommendation[];
  referenced_orders: AiOrderReference[];
  model: string;
}

export interface AiConversationSummary {
  conversation_id: string;
  title: string;
  updated_at: string;
  message_count: number;
}

export interface AiConversationDetail {
  conversation_id: string;
  title: string;
  messages: AiMessage[];
}
