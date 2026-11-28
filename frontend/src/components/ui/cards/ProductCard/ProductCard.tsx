import React, { useState } from "react";
import { Link } from "react-router-dom";
import { BackendProduct } from "../../../../api/productApi";
import { AWS_S3_BASE_URL } from "../../../../constants";
import { useComparison } from "../../../../context/ComparisonContext";
import SparklesIcon from "@mui/icons-material/AutoAwesomeOutlined";
import CheckIcon from "@mui/icons-material/Check";

interface ProductCardProps {
  product: BackendProduct;
}

export default function ProductCard({ product }: ProductCardProps) {
  const [imageLoaded, setImageLoaded] = useState(false);
  const { toggleProduct, isProductSelected } = useComparison();
  const selected = isProductSelected(product.id);

  const fallbackImage =
    "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=700&q=80";

  const rawUrl = product?.image_url;
  const imageUrl = rawUrl
    ? rawUrl.startsWith("http")
      ? rawUrl
      : `${AWS_S3_BASE_URL || ""}${rawUrl}`
    : fallbackImage;

  // Calculate discount percentage
  const discountPercent =
    product.sale_price && product.price > product.sale_price
      ? Math.round(((product.price - product.sale_price) / product.price) * 100)
      : null;

  // Key spec highlight snippet
  const specSnippet = (() => {
    if (!product.specifications) return null;
    const s = product.specifications;
    if (s["RAM"] && s["Storage"]) return `${s["RAM"]} · ${s["Storage"]}`;
    if (s["Processor"]) return s["Processor"];
    if (s["Material"]) return s["Material"];
    if (s["Type"]) return s["Type"];
    return null;
  })();

  const handleAskAI = (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    window.dispatchEvent(
      new CustomEvent("shopmate:open-product-chat", {
        detail: { product },
      })
    );
  };

  return (
    <article className="group flex flex-col bg-white rounded-xl border border-gray-100 hover:border-gray-200 shadow-2xs hover:shadow-lg transition-all duration-300 overflow-hidden">
      {/* Product Image Container */}
      <div className="relative block w-full aspect-[4/5] bg-gray-50 overflow-hidden">
        <Link to={`/products/${product.slug}`} className="block w-full h-full">
          <img
            src={imageUrl}
            alt={product.product_name}
            onLoad={() => setImageLoaded(true)}
            onError={(e) => {
              (e.target as HTMLImageElement).src = fallbackImage;
            }}
            className={`w-full h-full object-cover object-center transition-transform duration-700 ease-out group-hover:scale-105 ${
              imageLoaded ? "opacity-100" : "opacity-0"
            }`}
          />
        </Link>

        {/* Top Badges */}
        <div className="absolute top-2.5 left-2.5 flex flex-col gap-1 z-10 pointer-events-none">
          {discountPercent && (
            <span className="text-[10px] tracking-wider uppercase font-bold px-2 py-0.5 rounded-full bg-rose-600 text-white shadow-xs">
              {discountPercent}% OFF
            </span>
          )}
          {product.product_type && (
            <span className="text-[9.5px] tracking-wider uppercase font-medium px-2 py-0.5 rounded-full bg-white/90 text-gray-700 backdrop-blur-xs shadow-2xs">
              {product.product_type}
            </span>
          )}
        </div>

        {/* Top-Right Quick Actions: Compare Pill & Ask AI */}
        <div className="absolute top-2.5 right-2.5 flex items-center gap-1.5 z-20">
          {/* Ask AI Pill Button */}
          <button
            type="button"
            onClick={handleAskAI}
            className="w-7 h-7 rounded-full bg-white/95 hover:bg-violet-600 text-violet-700 hover:text-white flex items-center justify-center transition-all shadow-xs backdrop-blur-xs cursor-pointer opacity-90 group-hover:opacity-100 border border-violet-100 hover:border-violet-600"
            title="Ask AI about this product"
            aria-label={`Ask AI about ${product.product_name}`}
          >
            <SparklesIcon sx={{ fontSize: 13 }} />
          </button>

          {/* Compare Toggle Button */}
          <button
            type="button"
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              toggleProduct(product);
            }}
            className={`flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-semibold transition-all shadow-xs cursor-pointer ${
              selected
                ? "bg-gradient-to-r from-violet-700 to-purple-700 text-white shadow-violet-500/20"
                : "bg-white/90 text-gray-700 hover:bg-white hover:text-black opacity-90 group-hover:opacity-100 backdrop-blur-xs border border-gray-200"
            }`}
            title={selected ? "Remove from comparison" : "Add to comparison"}
            aria-label={`Compare ${product.product_name}`}
          >
            <span
              className={`w-3 h-3 rounded-full flex items-center justify-center text-[8px] transition-colors ${
                selected ? "bg-white text-violet-700" : "border border-gray-300"
              }`}
            >
              {selected && <CheckIcon sx={{ fontSize: 9 }} />}
            </span>
            <span>Compare</span>
          </button>
        </div>

        {/* Quick View Hover Strip */}
        <Link
          to={`/products/${product.slug}`}
          className="absolute bottom-0 inset-x-0 bg-stone-950/90 text-white py-2 text-center text-[11px] uppercase tracking-wider font-semibold opacity-0 group-hover:opacity-100 transition-opacity duration-200 backdrop-blur-xs flex items-center justify-center gap-1"
        >
          <span>View Details</span>
          <span className="text-xs">→</span>
        </Link>
      </div>

      {/* Product Content Details */}
      <div className="p-3.5 flex flex-col flex-1 justify-between gap-2">
        <div className="space-y-1">
          <Link
            to={`/products/${product.slug}`}
            className="text-[13px] font-semibold text-gray-900 group-hover:text-black line-clamp-2 leading-snug transition-colors"
          >
            {product.product_name}
          </Link>

          {/* Structured Spec Snippet */}
          {specSnippet && (
            <p className="text-[11px] text-gray-500 font-medium line-clamp-1">
              {specSnippet}
            </p>
          )}
        </div>

        {/* Pricing & Stock Status */}
        <div className="pt-1.5 border-t border-gray-50 flex items-center justify-between">
          <div className="flex items-baseline gap-1.5">
            {product.sale_price ? (
              <>
                <span className="text-[14px] font-bold text-gray-950">
                  ₹{Math.round(product.sale_price).toLocaleString("en-IN")}
                </span>
                <span className="text-[11px] text-gray-400 line-through">
                  ₹{Math.round(product.price).toLocaleString("en-IN")}
                </span>
              </>
            ) : (
              <span className="text-[14px] font-bold text-gray-950">
                ₹{Math.round(product.price).toLocaleString("en-IN")}
              </span>
            )}
          </div>

          <span className="text-[10px] font-medium text-emerald-600 flex items-center gap-1">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 inline-block" />
            In Stock
          </span>
        </div>
      </div>
    </article>
  );
}
