import { apiClient } from "./client";
import { BackendProduct } from "./productApi";

export interface CartItemProduct extends BackendProduct {}

export interface BackendCartItem {
  id: number;
  cart_id: number;
  product_id: number;
  product_size_id: number;
  size: string;
  quantity: number;
  price: number;
  subtotal: number;
  product?: CartItemProduct | null;
}

export interface BackendCart {
  id: number;
  user_id: string;
  items: BackendCartItem[];
  total_items: number;
  subtotal: number;
  tax: number;
  total: number;
  created_at?: string;
}

export interface AddItemPayload {
  product_id: number;
  size?: string;
  product_size_id?: number;
  quantity?: number;
}

export const cartApi = {
  /**
   * Retrieve the current authenticated user's cart.
   */
  async getCart(): Promise<BackendCart> {
    return apiClient<BackendCart>("/cart");
  },

  /**
   * Add a product variant to the cart.
   */
  async addItem(payload: AddItemPayload): Promise<BackendCart> {
    return apiClient<BackendCart>("/cart/items", {
      method: "POST",
      body: JSON.stringify({
        product_id: payload.product_id,
        size: payload.size,
        product_size_id: payload.product_size_id,
        quantity: payload.quantity || 1,
      }),
    });
  },

  /**
   * Update item quantity in the cart.
   */
  async updateQuantity(itemId: number, quantity: number): Promise<BackendCart> {
    return apiClient<BackendCart>(`/cart/items/${itemId}`, {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    });
  },

  /**
   * Remove a specific item from the cart.
   */
  async removeItem(itemId: number): Promise<BackendCart> {
    return apiClient<BackendCart>(`/cart/items/${itemId}`, {
      method: "DELETE",
    });
  },

  /**
   * Clear all items from the cart.
   */
  async clearCart(): Promise<BackendCart> {
    return apiClient<BackendCart>("/cart", {
      method: "DELETE",
    });
  },
};
