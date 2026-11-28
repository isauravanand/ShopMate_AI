import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import ChatWidget from "../ChatWidget";
import ProductRecommendationCard from "../ProductRecommendationCard";
import TypingIndicator from "../TypingIndicator";
import { assistantApi } from "../../../api/assistantApi";

// Mock assistant API
jest.mock("../../../api/assistantApi", () => ({
  assistantApi: {
    sendMessage: jest.fn(),
    getConversations: jest.fn().mockResolvedValue([]),
    getConversationDetail: jest.fn().mockResolvedValue({ messages: [] }),
    renameConversation: jest.fn(),
    deleteConversation: jest.fn(),
  },
}));

// Mock AuthContext
jest.mock("../../../context/AuthContext", () => ({
  useAuth: () => ({
    user: { id: "123", email: "test@example.com", first_name: "Aria" },
    isAuthenticated: true,
    loading: false,
  }),
}));

// Mock CartContext
jest.mock("../../../context/CartContext", () => ({
  useCart: () => ({
    cart: null,
    totalItems: 0,
    addToCart: jest.fn().mockResolvedValue(true),
    refreshCart: jest.fn(),
    isCartOpen: false,
    setIsCartOpen: jest.fn(),
  }),
}));

describe("AI Chat Interface Components", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    sessionStorage.clear();
    // Mock scrollIntoView
    window.HTMLElement.prototype.scrollIntoView = jest.fn();
  });

  test("ChatWidget renders floating button and opens drawer on click", async () => {
    render(
      <BrowserRouter>
        <ChatWidget />
      </BrowserRouter>
    );

    const openButton = screen.getByLabelText(/Open ShopMate AI Concierge/i);
    expect(openButton).toBeInTheDocument();
    expect(screen.getByText(/Concierge/i)).toBeInTheDocument();

    // Drawer should not be in DOM initially
    expect(screen.queryByText(/ShopMate Concierge/i)).not.toBeInTheDocument();

    // Click to open
    fireEvent.click(openButton);

    // Drawer should open with header
    expect(screen.getByText(/ShopMate Concierge/i)).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/Ask for style advice/i)).toBeInTheDocument();
  });

  test("User can send a message and receive assistant reply", async () => {
    (assistantApi.sendMessage as jest.Mock).mockResolvedValueOnce({
      conversation_id: "conv-123",
      message_id: "msg-456",
      role: "assistant",
      content: "I recommend the Cashmere Turtleneck in Charcoal.",
      created_at: new Date().toISOString(),
    });

    render(
      <BrowserRouter>
        <ChatWidget />
      </BrowserRouter>
    );

    // Open drawer
    fireEvent.click(screen.getByLabelText(/Open ShopMate AI Concierge/i));

    const input = screen.getByPlaceholderText(/Ask for style advice/i);
    fireEvent.change(input, { target: { value: "Recommend winter sweaters" } });

    const sendBtn = screen.getByLabelText(/Send message/i);
    fireEvent.click(sendBtn);

    // User message should appear optimistically
    expect(screen.getByText("Recommend winter sweaters")).toBeInTheDocument();

    // Assistant response should render
    await waitFor(() => {
      expect(
        screen.getByText("I recommend the Cashmere Turtleneck in Charcoal.")
      ).toBeInTheDocument();
    });
  });

  test("ProductRecommendationCard renders product details and handles add to bag", async () => {
    const mockProduct = {
      id: 42,
      slug: "cashmere-overcoat",
      name: "Cashmere Overcoat",
      price: 495.0,
      sale_price: 395.0,
      blurb: "Double-faced Italian cashmere",
      available_sizes: ["S", "M", "L"],
      in_stock: true,
    };

    render(
      <BrowserRouter>
        <ProductRecommendationCard product={mockProduct} />
      </BrowserRouter>
    );

    expect(screen.getByText("Cashmere Overcoat")).toBeInTheDocument();
    expect(screen.getByText("₹395")).toBeInTheDocument();
    expect(screen.getByText("₹495")).toBeInTheDocument();
    expect(screen.getByText("Sale")).toBeInTheDocument();

    const addBtn = screen.getByText(/Add to Bag/i);
    fireEvent.click(addBtn);

    await waitFor(() => {
      expect(screen.getByText(/Added/i)).toBeInTheDocument();
    });
  });

  test("TypingIndicator displays pulsing state and status text", () => {
    render(<TypingIndicator statusText="Consulting the catalog..." />);
    expect(screen.getByText("Consulting the catalog...")).toBeInTheDocument();
    expect(screen.getByText("SM")).toBeInTheDocument();
  });
});
