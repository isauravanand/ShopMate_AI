import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useCart } from "../../context/CartContext";
import { useAuth } from "../../context/AuthContext";
import { AWS_S3_BASE_URL } from "../../constants";
import ShoppingBagOutlinedIcon from "@mui/icons-material/ShoppingBagOutlined";
import CheckIcon from "@mui/icons-material/Check";

export interface RecommendedProduct {
  id: number;
  slug: string;
  name: string;
  price: number;
  sale_price?: number | null;
  blurb?: string | null;
  image_url?: string | null;
  available_sizes?: string[];
  in_stock?: boolean;
  match_reason?: string | null;
}

interface ProductRecommendationCardProps {
  product: RecommendedProduct;
  onAddedToCart?: () => void;
}

export const ProductRecommendationCard: React.FC<ProductRecommendationCardProps> = ({
  product,
  onAddedToCart,
}) => {
  const { addToCart } = useCart();
  const { isAuthenticated } = useAuth();
  const [selectedSize, setSelectedSize] = useState<string>(
    product.available_sizes && product.available_sizes.length > 0
      ? product.available_sizes[0]
      : ""
  );
  const [isAdding, setIsAdding] = useState(false);
  const [addedSuccess, setAddedSuccess] = useState(false);

  const formatPrice = (val: number) => {
    return `₹${Math.round(val).toLocaleString("en-IN")}`;
  };

  const isOutOfStock = product.in_stock === false;

  const fallbackImage =
    "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=600&q=80";

  const rawUrl = product.image_url;
  const imageUrl = rawUrl
    ? rawUrl.startsWith("http")
      ? rawUrl
      : `${AWS_S3_BASE_URL || ""}${rawUrl}`
    : fallbackImage;

  const handleAdd = async (e: React.MouseEvent) => {
    e.preventDefault();
    if (isOutOfStock) return;

    if (!isAuthenticated) {
      window.location.href = "/login";
      return;
    }

    setIsAdding(true);
    try {
      const success = await addToCart(product.id, selectedSize || undefined, 1);
      if (success) {
        setAddedSuccess(true);
        if (onAddedToCart) onAddedToCart();
        setTimeout(() => setAddedSuccess(false), 3000);
      }
    } catch (err) {
      console.error("Failed to add recommended product to bag", err);
    } finally {
      setIsAdding(false);
    }
  };

  return (
    <div className="my-2.5 bg-white border border-gray-200 rounded-lg overflow-hidden shadow-sm hover:shadow-md transition-all duration-300 flex flex-col sm:flex-row max-w-md">
      {/* Product Image */}
      <Link
        to={`/products/${product.slug}`}
        className="w-full sm:w-32 h-36 sm:h-auto bg-gray-50 flex-shrink-0 relative overflow-hidden block group"
      >
        <img
          src={imageUrl}
          alt={product.name}
          onError={(e) => {
            (e.target as HTMLImageElement).src = fallbackImage;
          }}
          className="w-full h-full object-cover object-center group-hover:scale-105 transition-transform duration-500"
        />
        <div className="absolute top-2 left-2 flex flex-col gap-1">
          {product.sale_price && (
            <span className="bg-black text-white text-[9px] font-semibold tracking-widest uppercase px-1.5 py-0.5">
              Sale
            </span>
          )}
          {isOutOfStock && (
            <span className="bg-red-600 text-white text-[9px] font-semibold tracking-widest uppercase px-1.5 py-0.5">
              Out of Stock
            </span>
          )}
        </div>
      </Link>

      {/* Details & Actions */}
      <div className="p-3.5 flex-1 flex flex-col justify-between">
        <div>
          <Link
            to={`/products/${product.slug}`}
            className="text-[13px] font-medium text-gray-900 hover:text-black line-clamp-1 transition-colors"
          >
            {product.name}
          </Link>

          {product.blurb && (
            <p className="text-[11px] text-gray-500 line-clamp-2 mt-0.5 font-light leading-relaxed">
              {product.blurb}
            </p>
          )}

          {/* Pricing */}
          <div className="mt-1.5 flex items-baseline gap-2">
            {product.sale_price ? (
              <>
                <span className="text-[13px] font-semibold text-black">
                  {formatPrice(product.sale_price)}
                </span>
                <span className="text-[11px] text-gray-400 line-through">
                  {formatPrice(product.price)}
                </span>
              </>
            ) : (
              <span className="text-[13px] font-semibold text-black">
                {formatPrice(product.price)}
              </span>
            )}
          </div>

          {/* Match Rationale / Explanation if provided */}
          {product.match_reason && (
            <div className="mt-1.5 text-[10px] text-gray-600 bg-gray-50 px-2 py-1 rounded border border-gray-100 line-clamp-2 italic">
              {product.match_reason}
            </div>
          )}

          {/* Size Selector if available */}
          {product.available_sizes && product.available_sizes.length > 0 && (
            <div className="mt-2 flex items-center gap-1.5 flex-wrap">
              <span className="text-[10px] text-gray-500 uppercase font-medium">Variant:</span>
              {product.available_sizes.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setSelectedSize(s)}
                  className={`text-[10px] px-2 py-0.5 border rounded-sm transition-all ${
                    selectedSize === s
                      ? "border-black bg-black text-white font-medium"
                      : "border-gray-200 text-gray-700 hover:border-gray-400 bg-white"
                  }`}
                >
                  {s}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Action Buttons */}
        <div className="mt-3 pt-2.5 border-t border-gray-100 flex items-center gap-2">
          <button
            type="button"
            onClick={handleAdd}
            disabled={isAdding || isOutOfStock}
            className={`flex-1 py-1.5 px-2.5 text-[11px] font-medium tracking-wider uppercase rounded-sm flex items-center justify-center gap-1.5 transition-all ${
              addedSuccess
                ? "bg-green-700 text-white"
                : isOutOfStock
                ? "bg-gray-200 text-gray-400 cursor-not-allowed"
                : "bg-black text-white hover:bg-gray-800 disabled:bg-gray-400"
            }`}
          >
            {addedSuccess ? (
              <>
                <CheckIcon sx={{ fontSize: 13 }} />
                <span>Added</span>
              </>
            ) : isAdding ? (
              <span>Adding...</span>
            ) : isOutOfStock ? (
              <span>Out of Stock</span>
            ) : (
              <>
                <ShoppingBagOutlinedIcon sx={{ fontSize: 13 }} />
                <span>Add to Bag</span>
              </>
            )}
          </button>

          <Link
            to={`/products/${product.slug}`}
            className="py-1.5 px-2.5 text-[11px] font-medium tracking-wider uppercase text-gray-700 hover:text-black border border-gray-200 hover:border-black rounded-sm transition-colors text-center"
          >
            Details
          </Link>
        </div>
      </div>
    </div>
  );
};

export default ProductRecommendationCard;
