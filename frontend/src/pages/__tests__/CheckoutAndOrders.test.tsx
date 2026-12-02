import React from "react";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { MemoryRouter, Routes, Route } from "react-router-dom";
import CheckoutPage from "../checkout/CheckoutPage";
import OrdersPage from "../orders/OrdersPage";
import OrderDetailPage from "../orders/OrderDetailPage";
import OrderConfirmationPage from "../orders/OrderConfirmationPage";
import { orderApi } from "../../api/orderApi";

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
  totalItems: 2,
  subtotal: 3000,
  tax: 210,
  total: 3210,
  loading: false,
  isCartOpen: false,
  setIsCartOpen: jest.fn(),
  addToCart: jest.fn(),
  updateQuantity: jest.fn(),
  removeItem: jest.fn(),
  clearCart: jest.fn(),
  refreshCart: jest.fn(),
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
      product_name: "Acer Aspire 5 Slim",
      image_url: "https://example.com/acer.jpg",
      size: "16GB RAM",
      quantity: 1,
      current_unit_price: 37990,
      cart_unit_price: 37990,
      line_total: 37990,
      available_stock: 5,
      is_available: true,
      price_changed: false,
    },
  ],
  total_items: 1,
  subtotal: 37990,
  discount_amount: 0,
  shipping_charge: 0,
  tax_amount: 2659.3,
  final_total: 40649.3,
  free_shipping_threshold: 999,
  amount_to_free_shipping: 0,
  has_price_changes: false,
  has_inventory_issues: false,
  warnings: [],
};

const mockOrderResponse = {
  id: 101,
  order_uuid: "22222222-2222-2222-2222-222222222222",
  order_number: "ORD-20261128-TEST1234",
  user_id: "11111111-1111-1111-1111-111111111111",
  subtotal: 37990,
  discount_amount: 0,
  shipping_charge: 0,
  tax_amount: 2659.3,
  final_total: 40649.3,
  shipping_address_snapshot: {
    full_name: "Saurav Anand",
    address_line1: "123 Tech Park",
    city: "Bengaluru",
    state: "Karnataka",
    postal_code: "560001",
    country: "India",
    phone: "+919876543210",
  },
  order_status: "PENDING",
  payment_status: "PENDING",
  created_at: "2026-11-28T12:00:00Z",
  updated_at: "2026-11-28T12:00:00Z",
  items: [
    {
      id: 1,
      product_id: 1,
      product_name: "Acer Aspire 5 Slim",
      product_image: "https://example.com/acer.jpg",
      selected_size: "16GB RAM",
      quantity: 1,
      unit_price: 37990,
      line_total: 37990,
    },
  ],
};

describe("Checkout and Order Management Components", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test("CheckoutPage renders preview details and order summary correctly", async () => {
    (orderApi.checkoutPreview as jest.Mock).mockResolvedValue(mockPreviewResponse);
    (orderApi.getAddresses as jest.Mock).mockResolvedValue([]);

    render(
      <MemoryRouter initialEntries={["/checkout"]}>
        <Routes>
          <Route path="/checkout" element={<CheckoutPage />} />
        </Routes>
      </MemoryRouter>
    );

    // Initial loading
    expect(screen.getByText(/Preparing secure checkout session/i)).toBeInTheDocument();

    // After loading resolves
    await waitFor(() => {
      expect(screen.getByText("Acer Aspire 5 Slim")).toBeInTheDocument();
      expect(screen.getByText(/Complimentary/i)).toBeInTheDocument();
      expect(screen.getByText(/Place Order/i)).toBeInTheDocument();
    });
  });

  test("CheckoutPage performs validation before placing order", async () => {
    (orderApi.checkoutPreview as jest.Mock).mockResolvedValue(mockPreviewResponse);
    (orderApi.getAddresses as jest.Mock).mockResolvedValue([]);

    render(
      <MemoryRouter initialEntries={["/checkout"]}>
        <Routes>
          <Route path="/checkout" element={<CheckoutPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Acer Aspire 5 Slim")).toBeInTheDocument();
    });

    const submitBtn = screen.getByText(/Place Order/i);
    fireEvent.click(submitBtn);

    // Address Line 1 is empty, validation error shown
    await waitFor(() => {
      expect(screen.getByText(/Please enter valid street address/i)).toBeInTheDocument();
    });
  });

  test("OrdersPage renders user order history correctly", async () => {
    (orderApi.getOrders as jest.Mock).mockResolvedValue({
      items: [mockOrderResponse],
      total: 1,
      page: 1,
      size: 10,
      pages: 1,
    });

    render(
      <MemoryRouter initialEntries={["/orders"]}>
        <Routes>
          <Route path="/orders" element={<OrdersPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("ORD-20261128-TEST1234")).toBeInTheDocument();
      expect(screen.getByText("Acer Aspire 5 Slim")).toBeInTheDocument();
      expect(screen.getByText("Pending")).toBeInTheDocument();
    });
  });

  test("OrderDetailPage renders item snapshot and pricing breakdown", async () => {
    (orderApi.getOrder as jest.Mock).mockResolvedValue(mockOrderResponse);

    render(
      <MemoryRouter initialEntries={["/orders/ORD-20261128-TEST1234"]}>
        <Routes>
          <Route path="/orders/:orderId" element={<OrderDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("ORD-20261128-TEST1234")).toBeInTheDocument();
      expect(screen.getByText("Bengaluru, Karnataka - 560001")).toBeInTheDocument();
      expect(screen.getByText("Cancel Order")).toBeInTheDocument();
    });
  });

  test("OrderConfirmationPage renders success message and order reference", async () => {
    (orderApi.getOrder as jest.Mock).mockResolvedValue(mockOrderResponse);

    render(
      <MemoryRouter initialEntries={["/orders/confirmation/ORD-20261128-TEST1234"]}>
        <Routes>
          <Route path="/orders/confirmation/:orderId" element={<OrderConfirmationPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/Order Confirmed!/i)).toBeInTheDocument();
      expect(screen.getByText("ORD-20261128-TEST1234")).toBeInTheDocument();
      expect(screen.getByText(/View All Orders/i)).toBeInTheDocument();
    });
  });
});
