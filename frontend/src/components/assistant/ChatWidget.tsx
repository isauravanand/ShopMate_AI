import React, { useState, useEffect } from "react";
import ChatDrawer from "./ChatDrawer";
import SparklesIcon from "@mui/icons-material/AutoAwesomeOutlined";
import { BackendProduct } from "../../api/productApi";

export const ChatWidget: React.FC = () => {
  const [isOpen, setIsOpen] = useState(false);
  const [attachedProduct, setAttachedProduct] = useState<BackendProduct | null>(null);

  // Global event listener to open chat with product context
  useEffect(() => {
    const handleProductChat = (e: any) => {
      if (e.detail?.product) {
        setAttachedProduct(e.detail.product);
        setIsOpen(true);
      }
    };

    window.addEventListener("shopmate:open-product-chat", handleProductChat);
    return () => window.removeEventListener("shopmate:open-product-chat", handleProductChat);
  }, []);

  // Global keyboard shortcut: Ctrl+K or Cmd+K toggles the assistant
  useEffect(() => {
    const handleKeyDown = (e: globalThis.KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setIsOpen((prev) => !prev);
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  return (
    <>
      {/* Floating Concierge Action Pill */}
      <aside aria-label="AI Shopping Assistant" className="fixed bottom-6 right-6 z-40">
        <button
          type="button"
          onClick={() => setIsOpen(true)}
          className="group relative flex items-center gap-2.5 bg-black text-white px-4 py-3 rounded-full shadow-lg hover:shadow-2xl hover:scale-[1.03] active:scale-[0.98] transition-all duration-300 border border-white/20"
          aria-label="Open ShopMate AI Concierge"
        >
          {/* Subtle Pulse ring */}
          <span className="absolute -inset-0.5 rounded-full bg-gradient-to-r from-gray-200 to-gray-400 opacity-20 blur-sm group-hover:opacity-40 transition-opacity" />

          {/* Sparkles Icon */}
          <span className="relative flex items-center justify-center w-5 h-5 text-white">
            <SparklesIcon sx={{ fontSize: 18 }} />
          </span>

          {/* Label */}
          <span className="relative text-[12px] uppercase font-semibold tracking-widest">
            Concierge
          </span>

          {/* Shortcut pill (desktop only) */}
          <span className="relative hidden md:inline-flex items-center text-[10px] text-gray-400 font-mono bg-white/10 px-1.5 py-0.5 rounded">
            ⌘K
          </span>
        </button>
      </aside>

      {/* Slide-out Chat Drawer */}
      <ChatDrawer
        isOpen={isOpen}
        onClose={() => setIsOpen(false)}
        attachedProduct={attachedProduct}
        onClearProduct={() => setAttachedProduct(null)}
      />
    </>
  );
};

export default ChatWidget;
