import React, { useState, useEffect, useCallback } from "react";
import {
  assistantApi,
  ProductComparisonResponse,
} from "../../api/assistantApi";
import { useComparison } from "../../context/ComparisonContext";
import { useCart } from "../../context/CartContext";
import { AWS_S3_BASE_URL } from "../../constants";

import CloseIcon from "@mui/icons-material/Close";
import SparklesIcon from "@mui/icons-material/AutoAwesomeOutlined";
import CheckCircleOutlineIcon from "@mui/icons-material/CheckCircleOutline";
import HighlightOffIcon from "@mui/icons-material/HighlightOff";
import ShoppingBagOutlinedIcon from "@mui/icons-material/ShoppingBagOutlined";
import { CircularProgress, Alert } from "@mui/material";

export const ProductComparisonModal: React.FC = () => {
  const {
    selectedProducts,
    isComparingModalOpen,
    setIsComparingModalOpen,
    clearSelected,
  } = useComparison();
  const { addToCart } = useCart();

  const [comparisonData, setComparisonData] =
    useState<ProductComparisonResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [customQuestion, setCustomQuestion] = useState("");
  const [addingId, setAddingId] = useState<number | null>(null);
  const [addedIds, setAddedIds] = useState<number[]>([]);

  const fetchComparison = useCallback(async (question?: string) => {
    if (selectedProducts.length < 2) return;
    setLoading(true);
    setError(null);
    try {
      const resp = await assistantApi.compareProducts({
        product_ids: selectedProducts.map((p) => p.id),
        question: question?.trim() || undefined,
      });
      setComparisonData(resp);
    } catch (err: any) {
      console.error("Comparison error:", err);
      setError(
        err?.message || "Failed to generate comparison. Please try again."
      );
    } finally {
      setLoading(false);
    }
  }, [selectedProducts]);

  useEffect(() => {
    if (isComparingModalOpen && selectedProducts.length >= 2) {
      fetchComparison();
    }
  }, [isComparingModalOpen, selectedProducts, fetchComparison]);

  if (!isComparingModalOpen) return null;

  const handleAddToCart = async (product: any) => {
    setAddingId(product.id);
    try {
      const sizeName =
        product.available_variants && product.available_variants.length > 0
          ? product.available_variants[0]
          : "Standard";
      await addToCart(product.id, sizeName, 1);
      setAddedIds((prev) => [...prev, product.id]);
    } catch (err) {
      console.error("Failed to add compared item to cart:", err);
    } finally {
      setAddingId(null);
    }
  };

  const getImageUrl = (url?: string | null) => {
    const fallback =
      "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=600&q=80";
    if (!url) return fallback;
    return url.startsWith("http")
      ? url
      : `${AWS_S3_BASE_URL || ""}${url}`;
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-black/50 backdrop-blur-sm flex items-center justify-center p-3 sm:p-6 animate-fadeIn">
      <div className="relative w-full max-w-5xl bg-white rounded-lg shadow-2xl flex flex-col max-h-[90vh] overflow-hidden border border-gray-200">
        {/* Modal Header */}
        <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between bg-white z-10">
          <div className="flex items-center gap-2">
            <span className="w-8 h-8 rounded-full bg-gradient-to-br from-violet-600 to-purple-700 text-white flex items-center justify-center shadow-xs">
              <SparklesIcon sx={{ fontSize: 16 }} />
            </span>
            <div>
              <h2 className="text-sm font-semibold uppercase tracking-wider text-violet-950">
                Intelligent Product Comparison
              </h2>
              <p className="text-[11px] text-gray-500 font-light">
                Authoritative specifications and AI trade-off analysis
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => {
                clearSelected();
                setIsComparingModalOpen(false);
              }}
              className="text-xs text-gray-400 hover:text-black uppercase tracking-wider px-2 py-1"
            >
              Reset
            </button>
            <button
              onClick={() => setIsComparingModalOpen(false)}
              className="p-1.5 text-gray-400 hover:text-black rounded-md"
              aria-label="Close comparison"
            >
              <CloseIcon sx={{ fontSize: 20 }} />
            </button>
          </div>
        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {error && (
            <Alert severity="error" onClose={() => setError(null)}>
              {error}
            </Alert>
          )}

          {/* Product Cards Row */}
          <div
            className={`grid gap-4 ${
              selectedProducts.length === 2
                ? "grid-cols-2"
                : "grid-cols-1 md:grid-cols-3"
            }`}
          >
            {selectedProducts.map((prod) => {
              const effPrice = prod.sale_price || prod.price;
              const isAdded = addedIds.includes(prod.id);
              const isBestVal =
                comparisonData?.best_value_recommendation?.product_id === prod.id;

              return (
                <div
                  key={prod.id}
                  className={`relative p-4 rounded-lg border transition-all flex flex-col justify-between ${
                    isBestVal
                      ? "border-black bg-gray-50/50 shadow-sm"
                      : "border-gray-200 bg-white"
                  }`}
                >
                  {isBestVal && (
                    <span className="absolute -top-2.5 left-4 bg-gradient-to-r from-violet-600 to-purple-600 text-white text-[9px] uppercase tracking-widest px-2.5 py-0.5 rounded-full font-bold shadow-xs">
                      Best Value Pick
                    </span>
                  )}

                  <div className="flex gap-3">
                    <img
                      src={getImageUrl(prod.image_url)}
                      alt={prod.product_name}
                      className="w-16 h-20 object-cover rounded bg-gray-100 flex-shrink-0"
                    />
                    <div className="flex-1 min-w-0">
                      <span className="text-[10px] uppercase tracking-wider text-gray-400 font-medium block truncate">
                        {prod.product_type}
                      </span>
                      <h3 className="text-xs sm:text-sm font-semibold text-gray-900 line-clamp-2 mt-0.5">
                        {prod.product_name}
                      </h3>
                      <div className="flex items-baseline gap-2 mt-1">
                        <span className="text-sm font-bold text-gray-950">
                          ₹{Math.round(effPrice).toLocaleString("en-IN")}
                        </span>
                        {prod.sale_price && (
                          <span className="text-xs text-gray-400 line-through">
                            ₹{Math.round(prod.price).toLocaleString("en-IN")}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => handleAddToCart(prod)}
                    disabled={addingId === prod.id || isAdded}
                    className={`mt-3 w-full py-2 px-3 text-xs uppercase tracking-wider font-semibold rounded flex items-center justify-center gap-1.5 transition-all ${
                      isAdded
                        ? "bg-green-600 text-white"
                        : "bg-black text-white hover:bg-gray-800"
                    }`}
                  >
                    <ShoppingBagOutlinedIcon sx={{ fontSize: 14 }} />
                    <span>
                      {addingId === prod.id
                        ? "Adding..."
                        : isAdded
                        ? "In Bag ✓"
                        : "Add to Bag"}
                    </span>
                  </button>
                </div>
              );
            })}
          </div>

          {/* Loading Indicator */}
          {loading && (
            <div className="py-12 flex flex-col items-center justify-center gap-3">
              <CircularProgress size={30} sx={{ color: "#111827" }} />
              <span className="text-xs uppercase tracking-widest text-gray-400 font-medium">
                Evaluating specifications &amp; trade-offs...
              </span>
            </div>
          )}

          {/* Comparison Content */}
          {!loading && comparisonData && (
            <div className="space-y-6">
              {/* Custom Inquire Box */}
              <div className="flex items-center gap-2 p-3 bg-gray-50 rounded-lg border border-gray-200">
                <input
                  type="text"
                  placeholder="Ask a specific comparison question (e.g. Which is better for programming?)..."
                  value={customQuestion}
                  onChange={(e) => setCustomQuestion(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && customQuestion.trim()) {
                      fetchComparison(customQuestion);
                    }
                  }}
                  className="flex-1 bg-white text-xs px-3 py-2 border border-gray-300 rounded focus:outline-none focus:border-black"
                />
                <button
                  type="button"
                  onClick={() => fetchComparison(customQuestion)}
                  disabled={loading}
                  className="bg-gradient-to-r from-violet-600 to-purple-600 hover:from-violet-700 hover:to-purple-700 text-white px-4 py-2 text-xs font-bold uppercase tracking-wider rounded-lg shadow-xs cursor-pointer"
                >
                  Analyze
                </button>
              </div>

              {/* AI Verdict & Best Value Card */}
              <div className="p-5 rounded-xl bg-gradient-to-br from-[#0e0725] via-[#1a0a38] to-[#12082b] text-white space-y-3 border border-violet-500/30 shadow-lg shadow-purple-950/20">
                <div className="flex items-center gap-2 text-violet-300 text-xs uppercase tracking-widest font-semibold">
                  <SparklesIcon sx={{ fontSize: 15 }} />
                  <span>AI Trade-Off Verdict</span>
                </div>
                <p className="text-xs sm:text-sm leading-relaxed font-light text-gray-200">
                  {comparisonData.verdict_explanation}
                </p>

                <div className="pt-3 border-t border-white/10 grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div>
                    <span className="text-[10px] text-gray-400 uppercase tracking-widest block font-medium">
                      Best Value Recommendation
                    </span>
                    <p className="font-semibold text-white mt-0.5">
                      {comparisonData.best_value_recommendation?.product_name} (
                      ₹
                      {Math.round(
                        comparisonData.best_value_recommendation?.price || 0
                      ).toLocaleString("en-IN")}
                      )
                    </p>
                    <p className="text-gray-300 text-[11px] mt-0.5">
                      {comparisonData.best_value_recommendation?.reason}
                    </p>
                  </div>

                  <div>
                    <span className="text-[10px] text-gray-400 uppercase tracking-widest block font-medium">
                      Price Differential
                    </span>
                    <p className="font-semibold text-white mt-0.5">
                      ₹
                      {Math.round(
                        comparisonData.price_comparison?.price_difference || 0
                      ).toLocaleString("en-IN")}{" "}
                      Spread
                    </p>
                    <p className="text-gray-300 text-[11px] mt-0.5">
                      {comparisonData.price_comparison?.summary}
                    </p>
                  </div>
                </div>
              </div>

              {/* Specifications Table */}
              <div className="border border-gray-200 rounded-lg overflow-hidden">
                <div className="px-4 py-3 bg-gray-50 border-b border-gray-200">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-gray-800">
                    Attribute-by-Attribute Breakdown
                  </h4>
                </div>
                <div className="overflow-x-auto">
                  <table className="min-w-full text-xs divide-y divide-gray-200">
                    <thead className="bg-gray-50 text-gray-500 text-[11px] uppercase tracking-wider">
                      <tr>
                        <th className="px-4 py-2.5 text-left font-semibold">
                          Dimension
                        </th>
                        {comparisonData.products.map((p) => (
                          <th
                            key={p.id}
                            className="px-4 py-2.5 text-left font-semibold text-gray-900"
                          >
                            {p.name}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100 bg-white">
                      {comparisonData.attribute_comparison.map(
                        (row, idx) => (
                          <tr
                            key={idx}
                            className={
                              idx % 2 === 0 ? "bg-white" : "bg-gray-50/40"
                            }
                          >
                            <td className="px-4 py-2.5 font-medium text-gray-900">
                              {row.attribute}
                            </td>
                            {comparisonData.products.map((p) => {
                              const val =
                                row.values[String(p.id)] || "Not available";
                              const isMissing = val === "Not available";

                              return (
                                <td
                                  key={p.id}
                                  className={`px-4 py-2.5 ${
                                    isMissing
                                      ? "text-gray-400 italic"
                                      : "text-gray-700"
                                  }`}
                                >
                                  {isMissing ? (
                                    <span className="bg-gray-100 px-2 py-0.5 rounded text-[10px]">
                                      Not available
                                    </span>
                                  ) : (
                                    val
                                  )}
                                </td>
                              );
                            })}
                          </tr>
                        )
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Advantages & Disadvantages */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {comparisonData.products.map((p) => {
                  const advs = comparisonData.advantages[String(p.id)] || [];
                  const disadvs =
                    comparisonData.disadvantages[String(p.id)] || [];

                  return (
                    <div
                      key={p.id}
                      className="border border-gray-200 rounded-lg p-4 space-y-3 bg-white"
                    >
                      <h4 className="text-xs font-bold text-gray-900 uppercase tracking-wider pb-2 border-b border-gray-100 truncate">
                        {p.name}
                      </h4>

                      <div>
                        <span className="text-[10px] uppercase tracking-wider font-semibold text-green-700 block mb-1">
                          Key Strengths
                        </span>
                        <ul className="space-y-1">
                          {advs.map((adv, aIdx) => (
                            <li
                              key={aIdx}
                              className="text-[11px] text-gray-600 flex items-start gap-1.5"
                            >
                              <CheckCircleOutlineIcon
                                sx={{ fontSize: 13 }}
                                className="text-green-600 mt-0.5 flex-shrink-0"
                              />
                              <span>{adv}</span>
                            </li>
                          ))}
                        </ul>
                      </div>

                      {disadvs.length > 0 && (
                        <div>
                          <span className="text-[10px] uppercase tracking-wider font-semibold text-gray-500 block mb-1">
                            Considerations &amp; Trade-offs
                          </span>
                          <ul className="space-y-1">
                            {disadvs.map((dis, dIdx) => (
                              <li
                                key={dIdx}
                                className="text-[11px] text-gray-500 flex items-start gap-1.5"
                              >
                                <HighlightOffIcon
                                  sx={{ fontSize: 13 }}
                                  className="text-gray-400 mt-0.5 flex-shrink-0"
                                />
                                <span>{dis}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>

              {/* Data Transparency Footnote */}
              {comparisonData.limitations_note && (
                <p className="text-[10px] text-gray-400 text-center italic">
                  {comparisonData.limitations_note}
                </p>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default ProductComparisonModal;

