import React, { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import { productApi, BackendProduct } from "../../api/productApi";
import AddToCart from "../../components/ui/buttons/AddToCart/AddToCart";
import { CircularProgress, Alert } from "@mui/material";
import { AWS_S3_BASE_URL } from "../../constants";
import LocalShippingOutlinedIcon from "@mui/icons-material/LocalShippingOutlined";
import AutorenewOutlinedIcon from "@mui/icons-material/AutorenewOutlined";
import VerifiedOutlinedIcon from "@mui/icons-material/VerifiedOutlined";
import KeyboardArrowDownIcon from "@mui/icons-material/KeyboardArrowDown";
import KeyboardArrowUpIcon from "@mui/icons-material/KeyboardArrowUp";
import SparklesIcon from "@mui/icons-material/AutoAwesomeOutlined";
import CheckIcon from "@mui/icons-material/Check";
import MemoryOutlinedIcon from "@mui/icons-material/MemoryOutlined";
import { useComparison } from "../../context/ComparisonContext";

export default function ProductPage() {
  const { productID } = useParams<{ productID: string }>();
  const [product, setProduct] = useState<BackendProduct | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const { toggleProduct, isProductSelected } = useComparison();

  // Variant selections
  const [selectedColor] = useState<string>("Default");
  const [selectedSize, setSelectedSize] = useState<string>("Standard");
  const [quantity, setQuantity] = useState<number>(1);

  // Accordion states
  const [descOpen, setDescOpen] = useState<boolean>(true);
  const [shippingOpen, setShippingOpen] = useState<boolean>(false);

  useEffect(() => {
    let isMounted = true;
    const fetchProduct = async () => {
      if (!productID) return;
      setLoading(true);
      setError(null);
      try {
        const data = await productApi.getProductBySlug(productID);
        if (isMounted) {
          setProduct(data);
          if (data.sizes && data.sizes.length > 0) {
            setSelectedSize(data.sizes[0].size);
          }
        }
      } catch (err: any) {
        if (isMounted) {
          setError(err?.message || "Failed to load product details.");
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };

    fetchProduct();
    return () => {
      isMounted = false;
    };
  }, [productID]);

  if (loading) {
    return (
      <div className="min-h-[600px] flex flex-col items-center justify-center gap-3 bg-white">
        <CircularProgress size={28} sx={{ color: "#111827" }} />
        <span className="text-xs uppercase tracking-widest text-gray-400 font-medium">
          Loading product specifications...
        </span>
      </div>
    );
  }

  if (error || !product) {
    return (
      <div className="max-w-xl mx-auto py-24 px-4 text-center bg-white">
        <Alert severity="error" className="mb-6">
          {error || "Product not found"}
        </Alert>
        <Link
          to="/products"
          className="inline-block text-xs uppercase tracking-widest font-semibold border-b border-black pb-1 hover:text-gray-600"
        >
          ← Return to All Collections
        </Link>
      </div>
    );
  }

  const rawUrl = product.image_url;
  const imageUrl = rawUrl
    ? rawUrl.startsWith("http")
      ? rawUrl
      : `${AWS_S3_BASE_URL || ""}${rawUrl}`
    : "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=800&q=80";

  const sizeOptions =
    product.sizes && product.sizes.length > 0
      ? product.sizes.map((s) => s.size)
      : ["Standard"];

  const discountPercent =
    product.sale_price && product.price > product.sale_price
      ? Math.round(((product.price - product.sale_price) / product.price) * 100)
      : null;

  const isSelectedForCompare = isProductSelected(product.id);

  // Specifications entries
  const specsMap = product.specifications || {};
  const hasSpecs = Object.keys(specsMap).length > 0;

  return (
    <div className="w-full bg-[#fbfbfb] pb-24">
      {/* Breadcrumbs Navigation */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
        <nav className="text-[11px] uppercase tracking-wider text-gray-400 flex items-center gap-2">
          <Link to="/" className="hover:text-black transition-colors">Home</Link>
          <span>/</span>
          <Link to="/products" className="hover:text-black transition-colors">Collections</Link>
          <span>/</span>
          <span className="text-gray-900 font-medium line-clamp-1">{product.product_name}</span>
        </nav>
      </div>

      {/* Main Two-Column Layout */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-start">
          {/* Left Column: Image Gallery (7 cols) */}
          <div className="lg:col-span-7 flex flex-col gap-4">
            <div className="w-full aspect-[4/5] bg-white rounded-2xl border border-gray-100 overflow-hidden relative shadow-xs">
              <img
                src={imageUrl}
                alt={product.product_name}
                className="w-full h-full object-cover object-center"
                onError={(e) => {
                  (e.target as HTMLImageElement).src =
                    "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=800&q=80";
                }}
              />
              {discountPercent && (
                <div className="absolute top-4 left-4">
                  <span className="text-[11px] uppercase tracking-wider font-bold px-3 py-1 rounded-full bg-rose-600 text-white shadow-xs">
                    {discountPercent}% OFF
                  </span>
                </div>
              )}
            </div>

            {/* Structured Specifications Card (Desktop left side bottom) */}
            {hasSpecs && (
              <div className="bg-white rounded-2xl border border-violet-100/90 p-5 shadow-xs">
                <div className="flex items-center gap-2 pb-3 mb-3 border-b border-violet-50">
                  <MemoryOutlinedIcon sx={{ fontSize: 18 }} className="text-violet-600" />
                  <h3 className="text-xs uppercase tracking-wider font-bold text-violet-950">
                    Technical Specifications
                  </h3>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  {Object.entries(specsMap).map(([key, val]) => (
                    <div
                      key={key}
                      className="p-2.5 rounded-lg bg-violet-50/40 border border-violet-100/70 flex flex-col gap-0.5"
                    >
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-violet-600">
                        {key}
                      </span>
                      <span className="text-[12px] font-medium text-gray-900">
                        {String(val)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Right Column: Product Info & Commerce Controls (5 cols) */}
          <div className="lg:col-span-5 bg-white p-6 sm:p-8 rounded-2xl border border-gray-100 shadow-xs flex flex-col gap-6">
            {/* Header: Category, Title, Pricing */}
            <div className="space-y-2 pb-4 border-b border-gray-100">
              {product.product_type && (
                <span className="text-[10px] uppercase tracking-[0.2em] font-semibold text-stone-500 px-2 py-0.5 rounded-full bg-stone-100 inline-block">
                  {product.product_type}
                </span>
              )}
              <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-gray-950 leading-snug">
                {product.product_name}
              </h1>

              {/* Price Row */}
              <div className="flex items-baseline gap-3 pt-1">
                {product.sale_price ? (
                  <>
                    <span className="text-2xl font-extrabold text-stone-950">
                      ₹{Math.round(product.sale_price).toLocaleString("en-IN")}
                    </span>
                    <span className="text-sm text-gray-400 line-through">
                      ₹{Math.round(product.price).toLocaleString("en-IN")}
                    </span>
                    <span className="text-xs font-semibold text-rose-600 bg-rose-50 px-2 py-0.5 rounded-full">
                      Save ₹{Math.round(product.price - product.sale_price).toLocaleString("en-IN")}
                    </span>
                  </>
                ) : (
                  <span className="text-2xl font-extrabold text-stone-950">
                    ₹{Math.round(product.price).toLocaleString("en-IN")}
                  </span>
                )}
              </div>

              {product.blurb && (
                <p className="text-xs text-gray-600 leading-relaxed pt-1">
                  {product.blurb}
                </p>
              )}
            </div>

            {/* Variant / Size Selector */}
            <div className="space-y-2">
              <div className="flex justify-between items-center text-xs">
                <span className="text-[11px] font-bold uppercase tracking-wider text-gray-700">
                  Select Configuration / Size
                </span>
                <span className="text-[10px] text-emerald-600 font-medium flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 inline-block" />
                  In Stock
                </span>
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                {sizeOptions.map((sz) => (
                  <button
                    key={sz}
                    type="button"
                    onClick={() => setSelectedSize(sz)}
                    className={`py-2 px-3.5 rounded-lg text-xs font-semibold tracking-wider uppercase transition-all cursor-pointer ${
                      selectedSize === sz
                        ? "bg-stone-950 text-white shadow-2xs"
                        : "bg-white border border-gray-200 text-gray-800 hover:border-black"
                    }`}
                  >
                    {sz}
                  </button>
                ))}
              </div>
            </div>

            {/* Quantity Stepper & Add to Bag */}
            <div className="space-y-3 pt-2">
              <div className="flex items-center gap-3">
                <div className="flex items-center border border-gray-200 rounded-lg bg-white overflow-hidden shadow-2xs">
                  <button
                    type="button"
                    disabled={quantity <= 1}
                    onClick={() => setQuantity(Math.max(1, quantity - 1))}
                    className="w-9 h-11 flex items-center justify-center text-gray-600 hover:text-black disabled:opacity-30 disabled:cursor-not-allowed"
                  >
                    –
                  </button>
                  <span className="w-10 text-center text-xs font-semibold">{quantity}</span>
                  <button
                    type="button"
                    onClick={() => setQuantity(quantity + 1)}
                    className="w-9 h-11 flex items-center justify-center text-gray-600 hover:text-black"
                  >
                    +
                  </button>
                </div>

                <div className="flex-1">
                  <AddToCart
                    product={product}
                    size={selectedSize}
                    color={selectedColor}
                    quantity={quantity}
                  />
                </div>
              </div>

              {/* Action Buttons: Ask AI & Compare */}
              <div className="flex flex-col sm:flex-row gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => {
                    window.dispatchEvent(
                      new CustomEvent("shopmate:open-product-chat", {
                        detail: { product },
                      })
                    );
                  }}
                  className="flex-1 flex items-center justify-center gap-2 py-3 px-4 rounded-xl bg-gradient-to-r from-violet-600 via-purple-600 to-indigo-600 hover:from-violet-700 hover:to-purple-700 transition-all text-xs uppercase tracking-wider font-bold cursor-pointer shadow-sm shadow-violet-500/25 text-white"
                >
                  <SparklesIcon sx={{ fontSize: 16 }} />
                  <span>Ask AI About This Product</span>
                </button>

                <button
                  type="button"
                  onClick={() => toggleProduct(product)}
                  className={`py-3 px-4 rounded-xl border text-xs uppercase tracking-wider font-semibold transition-all flex items-center justify-center gap-1.5 cursor-pointer shadow-2xs ${
                    isSelectedForCompare
                      ? "bg-gradient-to-r from-violet-700 to-purple-700 border-violet-700 text-white shadow-violet-500/20"
                      : "border-gray-200 bg-white text-gray-700 hover:border-violet-600 hover:text-violet-700"
                  }`}
                >
                  {isSelectedForCompare ? (
                    <>
                      <CheckIcon sx={{ fontSize: 15 }} />
                      <span>Added to Compare</span>
                    </>
                  ) : (
                    <span>+ Compare</span>
                  )}
                </button>
              </div>
            </div>

            {/* Trust Badges */}
            <div className="grid grid-cols-1 gap-2.5 py-4 border-y border-gray-100 text-xs text-gray-600">
              <div className="flex items-center gap-2.5">
                <LocalShippingOutlinedIcon sx={{ fontSize: 17 }} className="text-stone-900 shrink-0" />
                <span>Complimentary express delivery across India</span>
              </div>
              <div className="flex items-center gap-2.5">
                <AutorenewOutlinedIcon sx={{ fontSize: 17 }} className="text-stone-900 shrink-0" />
                <span>30-day effortless returns & exchanges</span>
              </div>
              <div className="flex items-center gap-2.5">
                <VerifiedOutlinedIcon sx={{ fontSize: 17 }} className="text-stone-900 shrink-0" />
                <span>1-year certified authentic brand warranty</span>
              </div>
            </div>

            {/* Collapsible Accordions */}
            <div className="flex flex-col divide-y divide-gray-100 text-xs">
              <div className="py-3">
                <button
                  type="button"
                  onClick={() => setDescOpen(!descOpen)}
                  className="w-full flex justify-between items-center text-left uppercase tracking-wider font-bold text-gray-900 cursor-pointer"
                >
                  <span>Detailed Description</span>
                  {descOpen ? <KeyboardArrowUpIcon fontSize="small" /> : <KeyboardArrowDownIcon fontSize="small" />}
                </button>
                {descOpen && (
                  <p className="pt-2 text-gray-600 leading-relaxed whitespace-pre-line text-[12.5px]">
                    {product.description || product.blurb || "Meticulously crafted with high-grade components."}
                  </p>
                )}
              </div>

              <div className="py-3">
                <button
                  type="button"
                  onClick={() => setShippingOpen(!shippingOpen)}
                  className="w-full flex justify-between items-center text-left uppercase tracking-wider font-bold text-gray-900 cursor-pointer"
                >
                  <span>Shipping & Returns</span>
                  {shippingOpen ? <KeyboardArrowUpIcon fontSize="small" /> : <KeyboardArrowDownIcon fontSize="small" />}
                </button>
                {shippingOpen && (
                  <p className="pt-2 text-gray-600 leading-relaxed text-[12.5px]">
                    Dispatched within 24 hours. Express transit takes 2–4 business days. Returns accepted within 30 days of delivery.
                  </p>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
