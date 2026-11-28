import React, { useState } from "react";
import SideDrawer from "../modal/SideDrawer/SideDrawer";
import { CircularProgress } from "@mui/material";
import { useCart } from "../../../context/CartContext";
import { useAuth } from "../../../context/AuthContext";
import { Link } from "react-router-dom";
import DeleteOutlineIcon from "@mui/icons-material/DeleteOutline";
import LockOutlinedIcon from "@mui/icons-material/LockOutlined";
import ArrowForwardOutlinedIcon from "@mui/icons-material/ArrowForwardOutlined";

export default function Cart() {
  const { isAuthenticated } = useAuth();
  const {
    items,
    totalItems,
    subtotal,
    tax,
    total,
    loading,
    isCartOpen,
    setIsCartOpen,
    updateQuantity,
    removeItem,
    clearCart,
  } = useCart();

  const [checkoutMessage, setCheckoutMessage] = useState<string | null>(null);

  // Free shipping threshold = ₹999
  const freeShippingThreshold = 999;
  const progressPercent = Math.min(100, Math.round((subtotal / freeShippingThreshold) * 100));
  const amountRemaining = Math.max(0, freeShippingThreshold - subtotal);
  const shippingFee = amountRemaining === 0 ? 0 : 99;

  const handleCheckout = () => {
    setCheckoutMessage("Thank you for choosing ShopMate Atelier! Secure checkout is ready.");
    setTimeout(() => setCheckoutMessage(null), 4000);
  };

  return (
    <SideDrawer
      open={isCartOpen}
      setOpen={setIsCartOpen}
      title={`Shopping Bag (${totalItems})`}
    >
      {!isAuthenticated ? (
        <div className="flex-1 flex flex-col items-center justify-center text-center px-4 py-12">
          <span className="text-[11px] uppercase tracking-[0.25em] text-gray-400 mb-2">
            Private Account Required
          </span>
          <h3 className="text-xl font-light text-gray-950 mb-3">
            Sign In to Access Your Bag
          </h3>
          <p className="text-xs text-gray-500 mb-8 max-w-xs leading-relaxed">
            Your shopping bag is saved to your account across devices.
          </p>
          <Link
            to="/login"
            onClick={() => setIsCartOpen(false)}
            className="w-full bg-black text-white text-xs uppercase tracking-[0.2em] font-medium py-3.5 hover:bg-neutral-800 transition-colors text-center"
          >
            Sign In
          </Link>
          <Link
            to="/register"
            onClick={() => setIsCartOpen(false)}
            className="mt-4 text-xs text-gray-500 hover:text-black uppercase tracking-wider underline"
          >
            Create an Account
          </Link>
        </div>
      ) : loading && items.length === 0 ? (
        <div className="flex-1 flex flex-col items-center justify-center py-20 gap-3">
          <CircularProgress size={24} sx={{ color: "#111827" }} />
          <span className="text-xs uppercase tracking-widest text-gray-400">
            Syncing your bag...
          </span>
        </div>
      ) : items.length === 0 ? (
        <div className="flex-1 flex flex-col items-center justify-center text-center px-4 py-16">
          <span className="text-[11px] uppercase tracking-[0.25em] text-gray-400 mb-2">
            Your Selection
          </span>
          <h3 className="text-xl font-light text-gray-900 mb-3">
            Your Shopping Bag is Empty
          </h3>
          <p className="text-xs text-gray-500 mb-8 max-w-xs leading-relaxed">
            Discover our curated collection of architectural wardrobe essentials.
          </p>
          <Link
            to="/products"
            onClick={() => setIsCartOpen(false)}
            className="w-full bg-black text-white text-xs uppercase tracking-[0.2em] font-medium py-3.5 hover:bg-neutral-800 transition-colors text-center"
          >
            Explore Collections
          </Link>
        </div>
      ) : (
        <div className="flex-1 flex flex-col justify-between">
          <div>
            {/* Free Shipping Progress Indicator */}
            <div className="mb-6 p-3.5 bg-gray-50 border border-gray-100 rounded-sm">
              <div className="flex justify-between items-center text-[11px] uppercase tracking-wider mb-2">
                <span className="font-medium text-gray-800">
                  {amountRemaining === 0 ? (
                    "✓ You've unlocked Complimentary Express Delivery!"
                  ) : (
                    <>Add ₹{Math.round(amountRemaining).toLocaleString("en-IN")} more for Free Shipping</>
                  )}
                </span>
                <span className="text-gray-400">{progressPercent}%</span>
              </div>
              <div className="w-full h-1 bg-gray-200 overflow-hidden">
                <div
                  className="h-full bg-black transition-all duration-500"
                  style={{ width: `${progressPercent}%` }}
                />
              </div>
            </div>

            {/* Cart Items List */}
            <div className="space-y-4 divide-y divide-gray-100 max-h-[calc(100vh-360px)] overflow-y-auto pr-1">
              {items.map((item) => {
                const img = item.product?.image_url;
                const imgSrc = img?.startsWith("http")
                  ? img
                  : "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=300&q=80";

                return (
                  <div key={item.id} className="pt-4 first:pt-0 flex gap-4">
                    {/* Item Image */}
                    <div className="w-20 h-24 bg-gray-50 overflow-hidden rounded-sm shrink-0 border border-gray-100">
                      <img
                        src={imgSrc}
                        alt={item.product?.product_name || "Item"}
                        className="w-full h-full object-cover"
                      />
                    </div>

                    {/* Item Details */}
                    <div className="flex-1 min-w-0 flex flex-col justify-between">
                      <div>
                        <div className="flex justify-between items-start gap-2">
                          <Link
                            to={`/products/${item.product?.slug || ""}`}
                            onClick={() => setIsCartOpen(false)}
                            className="text-xs font-normal text-gray-900 hover:underline line-clamp-1"
                          >
                            {item.product?.product_name || "Atelier Item"}
                          </Link>
                          <button
                            type="button"
                            onClick={() => removeItem(item.id)}
                            className="text-gray-400 hover:text-black p-0.5 focus:outline-none"
                            title="Remove item"
                          >
                            <DeleteOutlineIcon sx={{ fontSize: 16 }} />
                          </button>
                        </div>

                        <p className="text-[11px] text-gray-500 uppercase tracking-wider mt-0.5">
                          Size: {item.size || "Standard"}
                        </p>
                      </div>

                      <div className="flex justify-between items-end mt-2">
                        {/* Quantity Stepper */}
                        <div className="flex items-center border border-gray-200 bg-white">
                          <button
                            type="button"
                            disabled={item.quantity <= 1}
                            onClick={() => updateQuantity(item.id, item.quantity - 1)}
                            className="w-6 h-6 flex items-center justify-center text-xs text-gray-500 hover:text-black disabled:opacity-30 disabled:cursor-not-allowed"
                          >
                            –
                          </button>
                          <span className="w-7 text-center text-xs font-medium">
                            {item.quantity}
                          </span>
                          <button
                            type="button"
                            onClick={() => updateQuantity(item.id, item.quantity + 1)}
                            className="w-6 h-6 flex items-center justify-center text-xs text-gray-500 hover:text-black"
                          >
                            +
                          </button>
                        </div>

                        {/* Price */}
                        <div className="text-right">
                          <span className="text-xs font-semibold text-black">
                            ₹{Math.round(Number(item.subtotal || item.price * item.quantity)).toLocaleString("en-IN")}
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Cart Summary & Checkout */}
          <div className="pt-6 border-t border-gray-100 mt-6 bg-white shrink-0">
            {checkoutMessage && (
              <div className="mb-3 p-2.5 text-xs text-emerald-800 bg-emerald-50 border border-emerald-200">
                {checkoutMessage}
              </div>
            )}

            <div className="space-y-2 text-xs text-gray-600 mb-4">
              <div className="flex justify-between">
                <span>Subtotal</span>
                <span className="font-medium text-gray-900">
                  ₹{Math.round(subtotal).toLocaleString("en-IN")}
                </span>
              </div>
              <div className="flex justify-between">
                <span>Estimated Sales Tax</span>
                <span>₹{Math.round(tax).toLocaleString("en-IN")}</span>
              </div>
              <div className="flex justify-between">
                <span>Shipping</span>
                <span>{amountRemaining === 0 ? "Complimentary" : "₹99"}</span>
              </div>
              <div className="flex justify-between text-sm font-semibold text-gray-950 pt-2 border-t border-gray-100">
                <span>Total Due</span>
                <span>
                  ₹{Math.round(total + shippingFee).toLocaleString("en-IN")}
                </span>
              </div>
            </div>

            <button
              type="button"
              onClick={handleCheckout}
              className="w-full bg-black text-white text-xs uppercase tracking-[0.2em] font-medium py-4 hover:bg-neutral-800 transition-colors flex items-center justify-center gap-2 cursor-pointer shadow-sm"
            >
              <span>Proceed to Checkout</span>
              <ArrowForwardOutlinedIcon sx={{ fontSize: 15 }} />
            </button>

            <div className="flex justify-between items-center mt-3 text-[10px] text-gray-400 uppercase tracking-wider">
              <div className="flex items-center gap-1">
                <LockOutlinedIcon sx={{ fontSize: 12 }} />
                <span>256-Bit SSL Encrypted</span>
              </div>
              <button
                type="button"
                onClick={clearCart}
                className="hover:text-black underline cursor-pointer"
              >
                Clear Bag
              </button>
            </div>
          </div>
        </div>
      )}
    </SideDrawer>
  );
}
