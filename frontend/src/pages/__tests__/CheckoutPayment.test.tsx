import React from "react";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { MemoryRouter, Routes, Route } from "react-router-dom";
import CheckoutPage from "../checkout/CheckoutPage";
import OrderConfirmationPage from "../orders/OrderConfirmationPage";
import OrderDetailPage from "../orders/OrderDetailPage";
import { orderApi, paymentApi } from "../../api/orderApi";

jest.mock("../../api/orderApi");

const mockUser = {
  uuid: "11111111-1111-1111-1111-111111111111",
  id: "11111111-1111-1111-1111-111111111111",
  email: "buyer@example.com",
  first_name: "Saurav",
  last_name: "Anand",
};

const mockAuthContext = {
  user: mockUser,
  isAuthenticated: true,
  loading: false,
  login: jest.fn(),
  register: jest.fn(),
  logout: jest.fn(),
  googleLogin: jest.fn(),
  refreshUser: jest.fn(),
};

const mockCartContext = {
  cart: null,
  items: [],
  totalItems: 1,
  subtotal: 1500,
  tax: 0,
  total: 1500,
  loading: false,
  isCartOpen: false,
  setIsCartOpen: jest.fn(),
  addToCart: jest.fn(),
  updateQuantity: jest.fn(),
  removeItem: jest.fn(),
  clearCart: jest.fn(),
  refreshCart: jest.fn().mockResolvedValue(undefined),
};

jest.mock("../../context/AuthContext", () => ({
  useAuth: () => mockAuthContext,
  AuthProvider: ({ children }: any) => children,
}));

jest.mock("../../context/CartContext", () => ({
  useCart: () => mockCartContext,
  CartProvider: ({ children }: any) => children,
}));

const mockPreviewResponse = {
  items: [
    {
      product_id: 1,
      product_size_id: 10,
      product_name: "Premium Linen Shirt",
      image_url: "https://example.com/shirt.jpg",
      size: "M",
      quantity: 1,
      current_unit_price: 1500,
      cart_unit_price: 1500,
      line_total: 1500,
      available_stock: 5,
      is_available: true,
      price_changed: false,
    },
  ],
  total_items: 1,
  subtotal: 1500,
  discount_amount: 0,
  shipping_charge: 0,
  tax_amount: 0,
  final_total: 1500,
  free_shipping_threshold: 999,
  amount_to_free_shipping: 0,
  has_price_changes: false,
  has_inventory_issues: false,
  warnings: [],
};

const mockPendingOrder = {
  id: 201,
  order_uuid: "22222222-2222-2222-2222-222222222222",
  order_number: "ORD-20261129-RZP01",
  user_id: "11111111-1111-1111-1111-111111111111",
  subtotal: 1500,
  discount_amount: 0,
  shipping_charge: 0,
  tax_amount: 0,
  final_total: 1500,
  shipping_address_snapshot: {
    full_name: "Saurav Anand",
    address_line1: "123 Indiranagar",
    city: "Bengaluru",
    state: "Karnataka",
    postal_code: "560038",
    country: "India",
    phone: "+919876543210",
  },
  order_status: "PENDING",
  payment_status: "PENDING",
  created_at: "2026-11-29T10:00:00Z",
  updated_at: "2026-11-29T10:00:00Z",
  items: [
    {
      id: 1,
      product_id: 1,
      product_name: "Premium Linen Shirt",
      product_image: "https://example.com/shirt.jpg",
      selected_size: "M",
      quantity: 1,
      unit_price: 1500,
      line_total: 1500,
    },
  ],
};

const mockPaidOrder = {
  ...mockPendingOrder,
  id: 202,
  order_number: "ORD-20261129-PAID01",
  payment_status: "PAID",
};

describe("Razorpay Checkout & Payment Flow Frontend Tests", () => {
  let mockRazorpayInstance: any;

  beforeEach(() => {
    jest.clearAllMocks();

    mockRazorpayInstance = {
      open: jest.fn(),
      on: jest.fn(),
    };
    (window as any).Razorpay = jest.fn(() => mockRazorpayInstance);
  });

  afterEach(() => {
    delete (window as any).Razorpay;
  });

  test("1. CheckoutPage initiates Razorpay payment order when order is placed", async () => {
    (orderApi.checkoutPreview as jest.Mock).mockResolvedValue(mockPreviewResponse);
    (orderApi.getAddresses as jest.Mock).mockResolvedValue([
      {
        id: 1,
        full_name: "Saurav Anand",
        address_line1: "123 Indiranagar",
        city: "Bengaluru",
        state: "Karnataka",
        postal_code: "560038",
        country: "India",
        phone: "+919876543210",
        is_default: true,
      },
    ]);
    (orderApi.createOrder as jest.Mock).mockResolvedValue(mockPendingOrder);
    (orderApi.createPaymentOrder as jest.Mock).mockResolvedValue({
      key_id: "rzp_test_mock123",
      razorpay_order_id: "order_rzp_test_999",
      amount_in_paise: 150000,
      currency: "INR",
      order_number: "ORD-20261129-RZP01",
      payment_uuid: "uuid-pay-123",
    });

    render(
      <MemoryRouter initialEntries={["/checkout"]}>
        <Routes>
          <Route path="/checkout" element={<CheckoutPage />} />
          <Route path="/orders/confirmation/:orderId" element={<div>Order Confirmation Screen</div>} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Premium Linen Shirt")).toBeInTheDocument();
    });

    const submitBtn = screen.getByText(/Place Order/i);
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(orderApi.createOrder).toHaveBeenCalled();
      expect(orderApi.createPaymentOrder).toHaveBeenCalledWith(mockPendingOrder.id);
      expect((window as any).Razorpay).toHaveBeenCalled();
      expect(mockRazorpayInstance.open).toHaveBeenCalled();
    });
  });

  test("2. Razorpay success handler calls verifyPayment with correct signature parameters", async () => {
    (orderApi.checkoutPreview as jest.Mock).mockResolvedValue(mockPreviewResponse);
    (orderApi.getAddresses as jest.Mock).mockResolvedValue([
      {
        id: 1,
        full_name: "Saurav Anand",
        address_line1: "123 Indiranagar",
        city: "Bengaluru",
        state: "Karnataka",
        postal_code: "560038",
        country: "India",
        phone: "+919876543210",
        is_default: true,
      },
    ]);
    (orderApi.createOrder as jest.Mock).mockResolvedValue(mockPendingOrder);
    (orderApi.createPaymentOrder as jest.Mock).mockResolvedValue({
      key_id: "rzp_test_mock123",
      razorpay_order_id: "order_rzp_test_999",
      amount_in_paise: 150000,
      currency: "INR",
      order_number: "ORD-20261129-RZP01",
      payment_uuid: "uuid-pay-123",
    });
    (orderApi.verifyPayment as jest.Mock).mockResolvedValue({
      verified: true,
      payment_status: "PAID",
      order_status: "PENDING",
      payment_uuid: "uuid-pay-123",
      message: "Payment verified successfully.",
    });

    let capturedOptions: any = null;
    (window as any).Razorpay = jest.fn((options) => {
      capturedOptions = options;
      return mockRazorpayInstance;
    });

    render(
      <MemoryRouter initialEntries={["/checkout"]}>
        <Routes>
          <Route path="/checkout" element={<CheckoutPage />} />
          <Route path="/orders/confirmation/:orderId" element={<div>Order Confirmed!</div>} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Premium Linen Shirt")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText(/Place Order/i));

    await waitFor(() => {
      expect(capturedOptions).not.toBeNull();
    });

    // Simulate user completing payment in Razorpay modal
    await capturedOptions.handler({
      razorpay_order_id: "order_rzp_test_999",
      razorpay_payment_id: "pay_test_payment_1",
      razorpay_signature: "mock_signature_valid",
    });

    expect(orderApi.verifyPayment).toHaveBeenCalledWith({
      razorpay_order_id: "order_rzp_test_999",
      razorpay_payment_id: "pay_test_payment_1",
      razorpay_signature: "mock_signature_valid",
    });

    await waitFor(() => {
      expect(screen.getByText("Order Confirmed!")).toBeInTheDocument();
    });
  });

  test("3. Razorpay modal dismissal redirects gracefully to confirmation page", async () => {
    (orderApi.checkoutPreview as jest.Mock).mockResolvedValue(mockPreviewResponse);
    (orderApi.getAddresses as jest.Mock).mockResolvedValue([
      {
        id: 1,
        full_name: "Saurav Anand",
        address_line1: "123 Indiranagar",
        city: "Bengaluru",
        state: "Karnataka",
        postal_code: "560038",
        country: "India",
        phone: "+919876543210",
        is_default: true,
      },
    ]);
    (orderApi.createOrder as jest.Mock).mockResolvedValue(mockPendingOrder);
    (orderApi.createPaymentOrder as jest.Mock).mockResolvedValue({
      key_id: "rzp_test_mock123",
      razorpay_order_id: "order_rzp_test_999",
      amount_in_paise: 150000,
      currency: "INR",
      order_number: "ORD-20261129-RZP01",
      payment_uuid: "uuid-pay-123",
    });

    let capturedOptions: any = null;
    (window as any).Razorpay = jest.fn((options) => {
      capturedOptions = options;
      return mockRazorpayInstance;
    });

    render(
      <MemoryRouter initialEntries={["/checkout"]}>
        <Routes>
          <Route path="/checkout" element={<CheckoutPage />} />
          <Route path="/orders/confirmation/:orderId" element={<div>Order Confirmation Screen</div>} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Premium Linen Shirt")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText(/Place Order/i));

    await waitFor(() => {
      expect(capturedOptions).not.toBeNull();
    });

    // Simulate user closing Razorpay modal without completing payment
    capturedOptions.modal.ondismiss();

    await waitFor(() => {
      expect(screen.getByText("Order Confirmation Screen")).toBeInTheDocument();
    });
  });

  test("4. OrderConfirmationPage displays PENDING payment badge and Pay Now button", async () => {
    (orderApi.getOrder as jest.Mock).mockResolvedValue(mockPendingOrder);

    render(
      <MemoryRouter initialEntries={["/orders/confirmation/ORD-20261129-RZP01"]}>
        <Routes>
          <Route path="/orders/confirmation/:orderId" element={<OrderConfirmationPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("ORD-20261129-RZP01")).toBeInTheDocument();
      expect(screen.getAllByText("PENDING").length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText(/Pay Now via Razorpay/i)).toBeInTheDocument();
    });
  });

  test("5. OrderConfirmationPage displays PAID badge and hides Pay Now button when paid", async () => {
    (orderApi.getOrder as jest.Mock).mockResolvedValue(mockPaidOrder);

    render(
      <MemoryRouter initialEntries={["/orders/confirmation/ORD-20261129-PAID01"]}>
        <Routes>
          <Route path="/orders/confirmation/:orderId" element={<OrderConfirmationPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("ORD-20261129-PAID01")).toBeInTheDocument();
      expect(screen.getByText("PAID")).toBeInTheDocument();
      expect(screen.queryByText(/Pay Now via Razorpay/i)).not.toBeInTheDocument();
    });
  });

  test("6. OrderDetailPage displays PENDING payment status and Pay Now button", async () => {
    (orderApi.getOrder as jest.Mock).mockResolvedValue(mockPendingOrder);

    render(
      <MemoryRouter initialEntries={["/orders/ORD-20261129-RZP01"]}>
        <Routes>
          <Route path="/orders/:orderId" element={<OrderDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("ORD-20261129-RZP01")).toBeInTheDocument();
      expect(screen.getAllByText("PENDING").length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText(/Pay Now via Razorpay/i)).toBeInTheDocument();
    });
  });

  test("7. OrderDetailPage displays PAID status badge and hides Pay button for paid order", async () => {
    (orderApi.getOrder as jest.Mock).mockResolvedValue(mockPaidOrder);

    render(
      <MemoryRouter initialEntries={["/orders/ORD-20261129-PAID01"]}>
        <Routes>
          <Route path="/orders/:orderId" element={<OrderDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("ORD-20261129-PAID01")).toBeInTheDocument();
      expect(screen.getByText("PAID")).toBeInTheDocument();
      expect(screen.queryByText(/Pay Now via Razorpay/i)).not.toBeInTheDocument();
    });
  });

  test("8. OrderDetailPage allows user to launch Razorpay retry payment flow", async () => {
    (orderApi.getOrder as jest.Mock).mockResolvedValue(mockPendingOrder);
    (paymentApi.createPaymentOrder as jest.Mock).mockResolvedValue({
      key_id: "rzp_test_mock123",
      razorpay_order_id: "order_rzp_retry_555",
      amount_in_paise: 150000,
      currency: "INR",
      order_number: "ORD-20261129-RZP01",
      payment_uuid: "uuid-pay-retry",
    });

    render(
      <MemoryRouter initialEntries={["/orders/ORD-20261129-RZP01"]}>
        <Routes>
          <Route path="/orders/:orderId" element={<OrderDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/Pay Now via Razorpay/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText(/Pay Now via Razorpay/i));

    await waitFor(() => {
      expect(paymentApi.createPaymentOrder).toHaveBeenCalledWith(mockPendingOrder.id);
      expect((window as any).Razorpay).toHaveBeenCalled();
      expect(mockRazorpayInstance.open).toHaveBeenCalled();
    });
  });
});
