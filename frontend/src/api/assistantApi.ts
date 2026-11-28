import { apiClient } from "./client";

export interface ChatMessagePayload {
  conversation_id?: string;
  message: string;
}

export interface ChatMessageResponse {
  conversation_id: string;
  message_id: string;
  role: "assistant" | "user";
  content: string;
  created_at: string;
  metadata?: Record<string, any> | null;
}

export interface ConversationMessage {
  id: string;
  conversation_id: string;
  role: "assistant" | "user";
  content: string;
  created_at: string;
  metadata?: Record<string, any> | null;
}

export interface ConversationSummary {
  id: string;
  title: string | null;
  created_at: string;
  updated_at: string;
  message_count: number;
  last_message_preview: string | null;
}

export interface ConversationDetail {
  id: string;
  title: string | null;
  created_at: string;
  updated_at: string;
  messages: ConversationMessage[];
}

export interface RenameConversationPayload {
  title: string;
}

export interface DeleteConversationResponse {
  success: boolean;
  message: string;
}

export interface ProductChatMessagePayload {
  question: string;
  conversation_id?: string;
}

export interface ProductChatMessageResponse {
  conversation_id: string;
  message_id: string;
  role: "assistant";
  content: string;
  created_at: string;
  product: {
    id: number;
    slug: string;
    name: string;
    category?: string;
    price: number;
    sale_price?: number | null;
    image_url?: string | null;
    in_stock: boolean;
    total_stock: number;
    available_variants: string[];
    blurb?: string | null;
  };
  metadata?: Record<string, any> | null;
}

export interface ProductComparisonPayload {
  product_ids: number[];
  question?: string;
  conversation_id?: string;
}

export interface AttributeComparisonRow {
  attribute: string;
  values: Record<string, string>;
}

export interface ProductComparisonResponse {
  conversation_id: string;
  products: Array<{
    id: number;
    slug: string;
    name: string;
    category?: string;
    price: number;
    sale_price?: number | null;
    image_url?: string | null;
    in_stock: boolean;
    total_stock: number;
    available_variants: string[];
    blurb?: string | null;
  }>;
  attribute_comparison: AttributeComparisonRow[];
  advantages: Record<string, string[]>;
  disadvantages: Record<string, string[]>;
  missing_specifications: Record<string, string[]>;
  price_comparison: {
    cheapest_product_id: number;
    cheapest_product_name: string;
    cheapest_price: number;
    highest_price: number;
    price_difference: number;
    summary: string;
  };
  best_value_recommendation: {
    product_id: number;
    product_name: string;
    price: number;
    reason: string;
  };
  best_use_case_recommendation: Record<string, {
    product_id: number;
    product_name: string;
    explanation: string;
  }>;
  verdict_explanation: string;
  limitations_note?: string | null;
}

export const assistantApi = {
  /**
   * Send a user shopping query or cart action to the AI Assistant.
   */
  async sendMessage(payload: ChatMessagePayload): Promise<ChatMessageResponse> {
    return apiClient<ChatMessageResponse>("/api/assistant/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  /**
   * List all conversation threads owned by the authenticated user.
   */
  async getConversations(limit: number = 50, offset: number = 0): Promise<ConversationSummary[]> {
    return apiClient<ConversationSummary[]>(`/api/assistant/conversations?limit=${limit}&offset=${offset}`);
  },

  /**
   * Retrieve full conversation history for a given conversation thread.
   */
  async getConversationDetail(conversationId: string): Promise<ConversationDetail> {
    return apiClient<ConversationDetail>(`/api/assistant/conversations/${conversationId}`);
  },

  /**
   * Rename a conversation thread.
   */
  async renameConversation(conversationId: string, title: string): Promise<ConversationSummary> {
    return apiClient<ConversationSummary>(`/api/assistant/conversations/${conversationId}`, {
      method: "PATCH",
      body: JSON.stringify({ title }),
    });
  },

  /**
   * Delete a conversation thread and its messages.
   */
  async deleteConversation(conversationId: string): Promise<DeleteConversationResponse> {
    return apiClient<DeleteConversationResponse>(`/api/assistant/conversations/${conversationId}`, {
      method: "DELETE",
    });
  },

  /**
   * Ask the AI assistant a question about a specific catalog product.
   */
  async askAboutProduct(productId: number, payload: ProductChatMessagePayload): Promise<ProductChatMessageResponse> {
    return apiClient<ProductChatMessageResponse>(`/ai/products/${productId}/chat`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  /**
   * Intelligently compare 2 or 3 products using AI trade-off analysis.
   */
  async compareProducts(payload: ProductComparisonPayload): Promise<ProductComparisonResponse> {
    return apiClient<ProductComparisonResponse>("/ai/products/compare", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
};
