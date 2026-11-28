import React from "react";
import { useComparison } from "../../context/ComparisonContext";
import { AWS_S3_BASE_URL } from "../../constants";
import SparklesIcon from "@mui/icons-material/AutoAwesomeOutlined";
import CloseIcon from "@mui/icons-material/Close";

export const ComparisonBottomDock: React.FC = () => {
  const { selectedProducts, toggleProduct, clearSelected, setIsComparingModalOpen } =
    useComparison();

  if (selectedProducts.length === 0) return null;

  const fallback =
    "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=400&q=80";

  const canCompare = selectedProducts.length >= 2;

  return (
    <aside
      aria-label="Product Comparison Bar"
      className="fixed bottom-6 left-1/2 -translate-x-1/2 z-40 bg-white/95 backdrop-blur-md border border-violet-100 shadow-2xl shadow-purple-950/15 rounded-full px-4 sm:px-6 py-2.5 flex items-center gap-3 sm:gap-6 animate-fadeIn transition-all max-w-[95vw]"
    >
      {/* Selected Products Thumbnails */}
      <div className="flex items-center gap-2">
        {selectedProducts.map((p) => {
          const rawUrl = p.image_url;
          const url = rawUrl
            ? rawUrl.startsWith("http")
              ? rawUrl
              : `${AWS_S3_BASE_URL || ""}${rawUrl}`
            : fallback;

          return (
            <div key={p.id} className="relative group">
              <img
                src={url}
                alt={p.product_name}
                className="w-8 h-8 rounded-full object-cover border border-gray-300"
              />
              <button
                type="button"
                onClick={() => toggleProduct(p)}
                className="absolute -top-1 -right-1 bg-black text-white rounded-full w-3.5 h-3.5 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity"
                title={`Remove ${p.product_name}`}
                aria-label={`Remove ${p.product_name} from comparison`}
              >
                <CloseIcon sx={{ fontSize: 9 }} />
              </button>
            </div>
          );
        })}
      </div>

      {/* Status Label */}
      <div className="flex flex-col">
        <span className="text-[11px] font-semibold text-gray-900 tracking-wide">
          Compare ({selectedProducts.length}/3)
        </span>
        <span className="text-[9px] text-gray-400 font-light hidden sm:inline">
          {canCompare ? "Ready to compare" : "Select at least 2"}
        </span>
      </div>

      {/* Action Buttons */}
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={clearSelected}
          className="text-[10px] text-gray-400 hover:text-black uppercase tracking-wider px-2 py-1 font-medium"
        >
          Clear
        </button>

        <button
          type="button"
          onClick={() => setIsComparingModalOpen(true)}
          disabled={!canCompare}
          className={`flex items-center gap-1.5 px-4 py-1.5 rounded-full text-xs font-semibold uppercase tracking-wider transition-all ${
            canCompare
              ? "bg-gradient-to-r from-violet-600 via-purple-600 to-indigo-600 hover:from-violet-700 hover:to-purple-700 text-white shadow-md shadow-violet-500/25 cursor-pointer"
              : "bg-gray-100 text-gray-400 cursor-not-allowed"
          }`}
        >
          <SparklesIcon sx={{ fontSize: 13 }} />
          <span>Compare with AI</span>
        </button>
      </div>
    </aside>
  );
};

export default ComparisonBottomDock;

