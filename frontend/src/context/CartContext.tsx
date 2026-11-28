import React, { createContext, useContext, useState, useEffect, useCallback, ReactNode } from "react";
import { cartApi, BackendCart, BackendCartItem } from "../api/cartApi";
import { useAuth } from "./AuthContext";

export interface CartContextType {
  cart: BackendCart | null;
  items: BackendCartItem[];
  totalItems: number;
  subtotal: number;
  tax: number;
  total: number;
  loading: boolean;
  isCartOpen: boolean;
  setIsCartOpen: (open: boolean) => void;
  addToCart: (productId: number, size?: string, quantity?: number) => Promise<boolean>;
  updateQuantity: (itemId: number, quantity: number) => Promise<void>;
  removeItem: (itemId: number) => Promise<void>;
  clearCart: () => Promise<void>;
  refreshCart: () => Promise<void>;
}

const CartContext = createContext<CartContextType>({
  cart: null,
  items: [],
  totalItems: 0,
  subtotal: 0,
  tax: 0,
  total: 0,
  loading: false,
  isCartOpen: false,
  setIsCartOpen: () => {},
  addToCart: async () => false,
  updateQuantity: async () => {},
  removeItem: async () => {},
  clearCart: async () => {},
  refreshCart: async () => {},
});

export const CartProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const { isAuthenticated } = useAuth();
  const [cart, setCart] = useState<BackendCart | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [isCartOpen, setIsCartOpen] = useState<boolean>(false);

  const refreshCart = useCallback(async () => {
    if (!isAuthenticated) {
      setCart(null);
      return;
    }
    setLoading(true);
    try {
      const data = await cartApi.getCart();
      setCart(data);
    } catch (err) {
      console.error("Failed to load cart from backend", err);
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    if (isAuthenticated) {
      refreshCart();
    } else {
      setCart(null);
    }
  }, [isAuthenticated, refreshCart]);

  const addToCart = async (productId: number, size?: string, quantity: number = 1): Promise<boolean> => {
    if (!isAuthenticated) {
      return false;
    }
    setLoading(true);
    try {
      const updatedCart = await cartApi.addItem({
        product_id: productId,
        size,
        quantity,
      });
      setCart(updatedCart);
      setIsCartOpen(true);
      return true;
    } catch (err: any) {
      console.error("Failed to add item to cart:", err);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const updateQuantity = async (itemId: number, quantity: number) => {
    if (!isAuthenticated) return;
    setLoading(true);
    try {
      const updatedCart = await cartApi.updateQuantity(itemId, quantity);
      setCart(updatedCart);
    } catch (err) {
      console.error("Failed to update item quantity:", err);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const removeItem = async (itemId: number) => {
    if (!isAuthenticated) return;
    setLoading(true);
    try {
      const updatedCart = await cartApi.removeItem(itemId);
      setCart(updatedCart);
    } catch (err) {
      console.error("Failed to remove item from cart:", err);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const clearCart = async () => {
    if (!isAuthenticated) return;
    setLoading(true);
    try {
      const updatedCart = await cartApi.clearCart();
      setCart(updatedCart);
    } catch (err) {
      console.error("Failed to clear cart:", err);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  return (
    <CartContext.Provider
      value={{
        cart,
        items: cart?.items || [],
        totalItems: cart?.total_items || 0,
        subtotal: cart?.subtotal || 0,
        tax: cart?.tax || 0,
        total: cart?.total || 0,
        loading,
        isCartOpen,
        setIsCartOpen,
        addToCart,
        updateQuantity,
        removeItem,
        clearCart,
        refreshCart,
      }}
    >
      {children}
    </CartContext.Provider>
  );
};

export const useCart = () => useContext(CartContext);
