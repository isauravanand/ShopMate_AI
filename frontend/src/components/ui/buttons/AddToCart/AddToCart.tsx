import React, { useState } from "react";
import { CircularProgress } from "@mui/material";
import { useNavigate, useLocation } from "react-router-dom";
import { useCart } from "../../../../context/CartContext";
import { useAuth } from "../../../../context/AuthContext";
import { BackendProduct } from "../../../../api/productApi";

interface IAddToCart {
  product: BackendProduct;
  size: string;
  color?: string;
  quantity?: number;
}

export default function AddToCart({ product, size, quantity = 1 }: IAddToCart) {
  const { addToCart } = useCart();
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleAddToCart = async () => {
    setErrorMessage(null);

    if (!isAuthenticated) {
      navigate("/login", { state: { from: location.pathname } });
      return;
    }

    if (!product || !product.id) {
      setErrorMessage("Product details are unavailable.");
      return;
    }

    setIsSubmitting(true);
    try {
      await addToCart(product.id, size, quantity);
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to add to bag.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="w-full flex flex-col gap-2">
      {errorMessage && (
        <p className="text-xs text-red-600 bg-red-50 p-2.5 border border-red-200">
          {errorMessage}
        </p>
      )}

      <button
        type="button"
        disabled={isSubmitting}
        onClick={handleAddToCart}
        className="w-full bg-black text-white hover:bg-neutral-800 disabled:bg-gray-300 disabled:cursor-not-allowed text-xs uppercase tracking-[0.2em] font-medium py-4 px-6 transition-colors flex items-center justify-center gap-2 cursor-pointer shadow-sm"
      >
        {isSubmitting ? (
          <>
            <CircularProgress size={16} sx={{ color: "white" }} />
            <span>Adding to Bag...</span>
          </>
        ) : (
          <span>
            Add to Bag — ₹{Math.round(Number(product.sale_price || product.price) * quantity).toLocaleString("en-IN")}
          </span>
        )}
      </button>
    </div>
  );
}
