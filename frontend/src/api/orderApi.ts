import { apiClient } from "./client";

export interface ShippingAddress {
  id?: number;
  user_id?: string;
  full_name: string;
  address_line1: string;
  address_line2?: string;
  city: string;
  state: string;
  postal_code: string;
  country: string;
  phone: string;
  is_default?: boolean;
  save_address?: boolean;
}

export interface CheckoutPreviewItem {
  product_id: number;
  product_size_id?: number;
  product_name: string;
  image_url?: string;
  size: string;
  quantity: number;
  current_unit_price: number;
  cart_unit_price: number;
  line_total: number;
  available_stock: number;
  is_available: boolean;
  price_changed: boolean;
}

export interface CheckoutPreviewResponse {
  items: CheckoutPreviewItem[];
  total_items: number;
  subtotal: number;
  discount_amount: number;
  shipping_charge: number;
  tax_amount: number;
  final_total: number;
  free_shipping_threshold: number;
  amount_to_free_shipping: number;
  has_price_changes: boolean;
  has_inventory_issues: boolean;
  warnings: string[];
}

export interface OrderCreateRequest {
  shipping_address_id?: number;
  shipping_address?: ShippingAddress;
  idempotency_key?: string;
}

export interface OrderItemResponse {
  id: number;
  product_id?: number;
  product_size_id?: number;
  product_name: string;
  product_image?: string;
  selected_size?: string;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface OrderResponse {
  id: number;
  order_uuid: string;
  order_number: string;
  user_id: string;
  subtotal: number;
  discount_amount: number;
  shipping_charge: number;
  tax_amount: number;
  final_total: number;
  shipping_address_snapshot: Record<string, any>;
  shipping_address_id?: number;
  order_status: "PENDING" | "PROCESSING" | "SHIPPED" | "DELIVERED" | "CANCELLED" | string;
  payment_status: "PENDING" | "PAID" | "FAILED" | "REFUNDED" | string;
  idempotency_key?: string;
  created_at: string;
  updated_at: string;
  items: OrderItemResponse[];
}

export interface OrderListResponse {
  items: OrderResponse[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

// ---------------------------------------------------------------------------
// Payment API types
// ---------------------------------------------------------------------------

export interface PaymentCreateRequest {
  order_id: string;
}

export interface PaymentCreateResponse {
  key_id: string;
  razorpay_order_id: string;
  amount_in_paise: number;
  currency: string;
  order_number: string;
  payment_uuid: string;
}

export interface PaymentVerifyRequest {
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
}

export interface PaymentVerifyResponse {
  verified: boolean;
  payment_status: string;
  order_status: string;
  payment_uuid: string;
  message: string;
}

export interface PaymentStatusResponse {
  payment_uuid: string;
  status: string;
  order_id: number;
  order_number: string;
  amount: number;
  currency: string;
  provider: string;
  failure_reason?: string;
  created_at: string;
  verified_at?: string;
}

export const orderApi = {
  async checkoutPreview(): Promise<CheckoutPreviewResponse> {
    return apiClient<CheckoutPreviewResponse>("/orders/checkout/preview", {
      method: "POST",
    });
  },

  async createOrder(
    payload: OrderCreateRequest,
    idempotencyKey?: string
  ): Promise<OrderResponse> {
    const headers: Record<string, string> = {};
    if (idempotencyKey) {
      headers["X-Idempotency-Key"] = idempotencyKey;
    }
    return apiClient<OrderResponse>("/orders", {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
    });
  },

  async getOrders(page: number = 1, size: number = 10): Promise<OrderListResponse> {
    return apiClient<OrderListResponse>(`/orders?page=${page}&size=${size}`);
  },

  async getOrder(orderId: string | number): Promise<OrderResponse> {
    return apiClient<OrderResponse>(`/orders/${orderId}`);
  },

  async cancelOrder(orderId: string | number): Promise<OrderResponse> {
    return apiClient<OrderResponse>(`/orders/${orderId}/cancel`, {
      method: "POST",
    });
  },

  async getAddresses(): Promise<ShippingAddress[]> {
    return apiClient<ShippingAddress[]>("/orders/addresses");
  },

  async saveAddress(address: ShippingAddress): Promise<ShippingAddress> {
    return apiClient<ShippingAddress>("/orders/addresses", {
      method: "POST",
      body: JSON.stringify(address),
    });
  },

  async deleteAddress(addressId: number): Promise<void> {
    return apiClient<void>(`/orders/addresses/${addressId}`, {
      method: "DELETE",
    });
  },

  async createPaymentOrder(orderId: string | number): Promise<PaymentCreateResponse> {
    return paymentApi.createPaymentOrder(orderId);
  },

  async verifyPayment(payload: PaymentVerifyRequest): Promise<PaymentVerifyResponse> {
    return paymentApi.verifyPayment(payload);
  },

  async getPaymentStatus(paymentUuid: string): Promise<PaymentStatusResponse> {
    return paymentApi.getPaymentStatus(paymentUuid);
  },
};

export const paymentApi = {
  async createPaymentOrder(orderId: string | number): Promise<PaymentCreateResponse> {
    return apiClient<PaymentCreateResponse>("/payments/create-order", {
      method: "POST",
      body: JSON.stringify({ order_id: String(orderId) }),
    });
  },

  async verifyPayment(payload: PaymentVerifyRequest): Promise<PaymentVerifyResponse> {
    return apiClient<PaymentVerifyResponse>("/payments/verify", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async getPaymentStatus(paymentUuid: string): Promise<PaymentStatusResponse> {
    return apiClient<PaymentStatusResponse>(`/payments/${paymentUuid}`);
  },
};
