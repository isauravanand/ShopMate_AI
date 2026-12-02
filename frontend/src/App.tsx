import React from "react";
import "./App.css";

import Navigation from "./components/shared/navigation/Navigation";
import Footer from "./components/shared/footer/Footer";
import ChatWidget from "./components/assistant/ChatWidget";
import ComparisonBottomDock from "./components/assistant/ComparisonBottomDock";
import ProductComparisonModal from "./components/assistant/ProductComparisonModal";
import { BrowserRouter, Routes, Route } from "react-router-dom";

// Page Imports
import Products from "./pages/product/Products";
import ProductPage from "./pages/product/ProductPage";
import Login from "./pages/auth/Login";
import Register from "./pages/auth/Register";
import CheckoutPage from "./pages/checkout/CheckoutPage";
import OrdersPage from "./pages/orders/OrdersPage";
import OrderDetailPage from "./pages/orders/OrderDetailPage";
import OrderConfirmationPage from "./pages/orders/OrderConfirmationPage";

// Context Providers
import { AuthProvider } from "./context/AuthContext";
import { CartProvider } from "./context/CartContext";
import { ComparisonProvider } from "./context/ComparisonContext";

function App() {
  return (
    <div className="min-h-screen bg-white text-gray-900 flex flex-col font-sans selection:bg-black selection:text-white">
      <AuthProvider>
        <CartProvider>
          <ComparisonProvider>
            <BrowserRouter>
              <Navigation />
              <main className="flex-1 w-full bg-white">
                <Routes>
                  <Route path="/" element={<Products />} />
                  <Route path="/register" element={<Register />} />
                  <Route path="/login" element={<Login />} />
                  <Route path="/products" element={<Products />} />
                  <Route path="/products/:productID" element={<ProductPage />} />
                  <Route path="/checkout" element={<CheckoutPage />} />
                  <Route path="/orders" element={<OrdersPage />} />
                  <Route path="/orders/:orderId" element={<OrderDetailPage />} />
                  <Route path="/orders/confirmation/:orderId" element={<OrderConfirmationPage />} />
                </Routes>
              </main>
              <ChatWidget />
              <ComparisonBottomDock />
              <ProductComparisonModal />
              <Footer />
            </BrowserRouter>
          </ComparisonProvider>
        </CartProvider>
      </AuthProvider>
    </div>
  );
}

export default App;
