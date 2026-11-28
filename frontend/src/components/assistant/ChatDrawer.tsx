import React, { useState, useEffect, useRef, useCallback } from "react";
import { Link } from "react-router-dom";
import {
  assistantApi,
  ConversationMessage,
  ConversationSummary,
} from "../../api/assistantApi";
import { BackendProduct } from "../../api/productApi";
import { AWS_S3_BASE_URL } from "../../constants";
import { useAuth } from "../../context/AuthContext";
import { useCart } from "../../context/CartContext";
import ChatMessage from "./ChatMessage";
import ChatInput from "./ChatInput";
import TypingIndicator from "./TypingIndicator";
import ConversationSidebar from "./ConversationSidebar";

import CloseIcon from "@mui/icons-material/Close";
import HistoryOutlinedIcon from "@mui/icons-material/HistoryOutlined";
import AddOutlinedIcon from "@mui/icons-material/AddOutlined";
import SparklesIcon from "@mui/icons-material/AutoAwesomeOutlined";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import RefreshIcon from "@mui/icons-material/Refresh";

interface ChatDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  attachedProduct?: BackendProduct | null;
  onClearProduct?: () => void;
}

const PRODUCT_SUGGESTED_QUESTIONS = [
  "Is this worth buying?",
  "Explain its specifications",
  "What are its disadvantages?",
  "Is it good for beginners?",
];

const STORAGE_ACTIVE_CONV_KEY = "shopmate_active_chat_conv_id";

export const ChatDrawer: React.FC<ChatDrawerProps> = ({
  isOpen,
  onClose,
  attachedProduct,
  onClearProduct,
}) => {
  const { isAuthenticated, user } = useAuth();
  const { refreshCart } = useCart();

  const [activeConversationId, setActiveConversationId] = useState<string | null>(() => {
    return sessionStorage.getItem(STORAGE_ACTIVE_CONV_KEY);
  });
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFailedMessage, setLastFailedMessage] = useState<string | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom of conversation
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    if (isOpen) {
      scrollToBottom();
    }
  }, [messages, isLoading, isOpen]);

  // Load conversation list when opened or auth changes
  const loadConversations = useCallback(async () => {
    if (!isAuthenticated) {
      setConversations([]);
      return;
    }
    try {
      const data = await assistantApi.getConversations();
      setConversations(data);
    } catch (err) {
      console.error("Failed to load conversations", err);
    }
  }, [isAuthenticated]);

  // Load active conversation details
  const loadActiveConversation = useCallback(async (convId: string) => {
    setIsLoading(true);
    setError(null);
    try {
      const detail = await assistantApi.getConversationDetail(convId);
      setMessages(detail?.messages || []);
      sessionStorage.setItem(STORAGE_ACTIVE_CONV_KEY, convId);
    } catch (err: any) {
      console.error("Failed to load conversation details", err);
      // If conversation no longer exists, reset to new thread
      if (err?.status === 404) {
        sessionStorage.removeItem(STORAGE_ACTIVE_CONV_KEY);
        setActiveConversationId(null);
        setMessages([]);
      } else {
        setError("Unable to load previous messages. Please try again.");
      }
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Initial load on open
  useEffect(() => {
    if (isOpen && isAuthenticated) {
      loadConversations();
      if (activeConversationId) {
        loadActiveConversation(activeConversationId);
      }
    }
  }, [isOpen, isAuthenticated, activeConversationId, loadConversations, loadActiveConversation]);

  // Handlers
  const handleSelectConversation = (id: string) => {
    setActiveConversationId(id);
    loadActiveConversation(id);
  };

  const handleNewConversation = () => {
    setActiveConversationId(null);
    sessionStorage.removeItem(STORAGE_ACTIVE_CONV_KEY);
    setMessages([]);
    setError(null);
    setLastFailedMessage(null);
  };

  const handleRenameConversation = async (id: string, newTitle: string) => {
    try {
      await assistantApi.renameConversation(id, newTitle);
      await loadConversations();
    } catch (err) {
      console.error("Failed to rename conversation", err);
    }
  };

  const handleDeleteConversation = async (id: string) => {
    try {
      await assistantApi.deleteConversation(id);
      if (activeConversationId === id) {
        handleNewConversation();
      }
      await loadConversations();
    } catch (err) {
      console.error("Failed to delete conversation", err);
    }
  };

  const handleSendMessage = async (userText: string) => {
    if (!userText.trim() || isLoading) return;

    setError(null);
    setLastFailedMessage(null);

    // Optimistic user turn
    const tempUserId = `temp-${Date.now()}`;
    const optimisticUserMessage: ConversationMessage = {
      id: tempUserId,
      conversation_id: activeConversationId || "",
      role: "user",
      content: userText,
      created_at: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, optimisticUserMessage]);
    setIsLoading(true);

    try {
      let resp: any;
      if (attachedProduct) {
        resp = await assistantApi.askAboutProduct(attachedProduct.id, {
          conversation_id: activeConversationId || undefined,
          question: userText,
        });
      } else {
        resp = await assistantApi.sendMessage({
          conversation_id: activeConversationId || undefined,
          message: userText,
        });
      }

      // Update active thread ID if this was a new thread
      if (!activeConversationId && resp.conversation_id) {
        setActiveConversationId(resp.conversation_id);
        sessionStorage.setItem(STORAGE_ACTIVE_CONV_KEY, resp.conversation_id);
      }

      // Append authoritative assistant message
      const assistantMsg: ConversationMessage = {
        id: resp.message_id,
        conversation_id: resp.conversation_id,
        role: "assistant",
        content: resp.content,
        created_at: resp.created_at,
        metadata: resp.metadata,
      };

      setMessages((prev) => [...prev, assistantMsg]);

      // Refresh threads list & refresh shopping bag state in the storefront
      loadConversations();
      refreshCart();
    } catch (err: any) {
      console.error("Assistant chat error", err);
      const errorMsg =
        err?.message || "Our shopping assistant is momentarily unavailable. Please try again.";
      setError(errorMsg);
      setLastFailedMessage(userText);
    } finally {
      setIsLoading(false);
    }
  };

  const handleRetry = () => {
    if (lastFailedMessage) {
      handleSendMessage(lastFailedMessage);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 overflow-hidden flex justify-end animate-fadeIn">
      {/* Dimmed Backdrop */}
      <div
        className="fixed inset-0 bg-black/30 backdrop-blur-sm transition-opacity"
        onClick={onClose}
      />

      {/* Drawer Panel */}
      <div className="relative w-full max-w-lg bg-white h-full shadow-2xl flex flex-col z-10 border-l border-gray-100">
        {/* Header */}
        <header className="px-5 py-4 border-b border-violet-900/40 bg-gradient-to-r from-[#0d0622] via-[#1a0c3b] to-[#12072e] text-white flex items-center justify-between z-10 shadow-xs">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-full bg-violet-600/30 text-violet-300 border border-violet-500/30 flex items-center justify-center">
              <SparklesIcon sx={{ fontSize: 16 }} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-[13px] font-semibold uppercase tracking-wider text-white">
                  ShopMate Concierge
                </h2>
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
              </div>
              <p className="text-[10px] text-violet-200/70 tracking-wide font-light">
                Personal Atelier Advisor &amp; Bag Assistant
              </p>
            </div>
          </div>

          {/* Action Icons */}
          <div className="flex items-center gap-1">
            {isAuthenticated && (
              <>
                <button
                  type="button"
                  onClick={() => setIsHistoryOpen(!isHistoryOpen)}
                  className={`p-2 rounded-md transition-colors ${
                    isHistoryOpen
                      ? "bg-violet-800/60 text-white"
                      : "text-violet-200/70 hover:text-white hover:bg-violet-900/40"
                  }`}
                  title="View Conversation Threads"
                  aria-label="View Conversation Threads"
                >
                  <HistoryOutlinedIcon sx={{ fontSize: 20 }} />
                </button>

                <button
                  type="button"
                  onClick={handleNewConversation}
                  className="p-2 text-violet-200/70 hover:text-white hover:bg-violet-900/40 rounded-md transition-colors"
                  title="New Conversation"
                  aria-label="New Conversation"
                >
                  <AddOutlinedIcon sx={{ fontSize: 20 }} />
                </button>
              </>
            )}

            <button
              type="button"
              onClick={onClose}
              className="p-2 text-violet-200/70 hover:text-white hover:bg-violet-900/40 rounded-md transition-colors ml-1"
              aria-label="Close assistant"
            >
              <CloseIcon sx={{ fontSize: 20 }} />
            </button>
          </div>
        </header>

        {/* Attached Product Header Context Banner */}
        {attachedProduct && (
          <div className="bg-violet-50/70 border-b border-violet-100 px-4 py-2.5 flex items-center justify-between gap-3 animate-fadeIn">
            <div className="flex items-center gap-2.5 overflow-hidden">
              <img
                src={
                  attachedProduct.image_url?.startsWith("http")
                    ? attachedProduct.image_url
                    : `${AWS_S3_BASE_URL || ""}${attachedProduct.image_url || ""}`
                }
                alt={attachedProduct.product_name}
                className="w-9 h-9 object-cover rounded bg-white border border-violet-200/60 flex-shrink-0"
              />
              <div className="min-w-0">
                <span className="text-[9px] uppercase tracking-wider text-violet-700 font-semibold block">
                  Product Consultation
                </span>
                <p className="text-xs font-semibold text-gray-900 truncate">
                  {attachedProduct.product_name}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2 flex-shrink-0">
              <span className="text-xs font-bold text-gray-950">
                ₹{Math.round(attachedProduct.sale_price || attachedProduct.price).toLocaleString("en-IN")}
              </span>
              {onClearProduct && (
                <button
                  type="button"
                  onClick={onClearProduct}
                  className="p-1 text-gray-400 hover:text-black rounded"
                  title="Clear product context"
                  aria-label="Clear product context"
                >
                  <CloseIcon sx={{ fontSize: 14 }} />
                </button>
              )}
            </div>
          </div>
        )}

        {/* Conversation Sidebar (Collapsible overlay) */}
        <ConversationSidebar
          isOpen={isHistoryOpen}
          onClose={() => setIsHistoryOpen(false)}
          conversations={conversations}
          activeConversationId={activeConversationId}
          onSelectConversation={handleSelectConversation}
          onNewConversation={handleNewConversation}
          onRenameConversation={handleRenameConversation}
          onDeleteConversation={handleDeleteConversation}
        />

        {/* Message Thread Body */}
        <div className="flex-1 overflow-y-auto px-4 py-4 bg-[#fafafa]/50">
          {!isAuthenticated ? (
            /* Unauthenticated Banner State */
            <div className="h-full flex flex-col items-center justify-center text-center p-6 space-y-4">
              <div className="w-12 h-12 rounded-full bg-gray-100 flex items-center justify-center text-gray-800">
                <SparklesIcon sx={{ fontSize: 24 }} />
              </div>
              <div className="max-w-xs">
                <h3 className="text-base font-semibold text-gray-900 tracking-tight">
                  Welcome to ShopMate Atelier
                </h3>
                <p className="text-[12px] text-gray-500 font-light mt-1.5 leading-relaxed">
                  Sign in to consult with your personal AI concierge, explore curated catalog
                  recommendations, and manage your shopping bag.
                </p>
              </div>
              <div className="flex flex-col sm:flex-row gap-2.5 w-full max-w-xs pt-2">
                <Link
                  to="/login"
                  onClick={onClose}
                  className="flex-1 py-2.5 px-4 bg-black text-white text-[11px] font-medium tracking-widest uppercase rounded-sm hover:bg-gray-800 transition-colors text-center shadow-sm"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  onClick={onClose}
                  className="flex-1 py-2.5 px-4 border border-gray-300 text-gray-800 text-[11px] font-medium tracking-widest uppercase rounded-sm hover:border-black transition-colors text-center"
                >
                  Join
                </Link>
              </div>
            </div>
          ) : messages.length === 0 ? (
            /* Empty State for authenticated user */
            <div className="h-full flex flex-col items-center justify-center text-center p-6 space-y-4">
              <div className="w-12 h-12 rounded-full bg-black text-white flex items-center justify-center shadow-sm">
                <SparklesIcon sx={{ fontSize: 24 }} />
              </div>
              <div className="max-w-xs">
                <h3 className="text-sm font-semibold text-gray-900 tracking-wide uppercase">
                  Atelier Concierge
                </h3>
                <p className="text-[12px] text-gray-500 font-light mt-1.5 leading-relaxed">
                  {user?.first_name ? `Good day, ${user.first_name}. ` : ""}
                  I am ready to help you find apparel, check sizes, compare luxury pieces, and
                  organize your shopping bag.
                </p>
              </div>

              {/* Starter Suggestions */}
              <div className="flex flex-col gap-2 w-full max-w-xs pt-2">
                <button
                  type="button"
                  onClick={() => handleSendMessage("Recommend minimalist overcoats under ₹25,000")}
                  className="text-left py-2 px-3 bg-white border border-gray-200/90 hover:border-violet-600 rounded-lg text-[12px] text-gray-800 transition-all shadow-xs hover:shadow-sm"
                >
                  &ldquo;Recommend minimalist overcoats under ₹25,000&rdquo;
                </button>
                <button
                  type="button"
                  onClick={() => handleSendMessage("What items are currently in my shopping bag?")}
                  className="text-left py-2 px-3 bg-white border border-gray-200/90 hover:border-violet-600 rounded-lg text-[12px] text-gray-800 transition-all shadow-xs hover:shadow-sm"
                >
                  &ldquo;What items are currently in my shopping bag?&rdquo;
                </button>
                <button
                  type="button"
                  onClick={() => handleSendMessage("Show me footwear on sale right now")}
                  className="text-left py-2 px-3 bg-white border border-gray-200/90 hover:border-violet-600 rounded-lg text-[12px] text-gray-800 transition-all shadow-xs hover:shadow-sm"
                >
                  &ldquo;Show me footwear on sale right now&rdquo;
                </button>
              </div>
            </div>
          ) : (
            /* Message Thread */
            <>
              {messages.map((m) => (
                <ChatMessage
                  key={m.id}
                  message={m}
                  onProductAddedToCart={refreshCart}
                />
              ))}

              {isLoading && <TypingIndicator />}

              {error && (
                <div className="my-3 p-3 bg-red-50 border border-red-200 rounded-lg text-[12px] text-red-800 flex items-start gap-2 animate-fadeIn">
                  <ErrorOutlineIcon sx={{ fontSize: 16 }} className="mt-0.5 text-red-600 flex-shrink-0" />
                  <div className="flex-1">
                    <p>{error}</p>
                    {lastFailedMessage && (
                      <button
                        type="button"
                        onClick={handleRetry}
                        className="mt-1.5 flex items-center gap-1 font-semibold underline text-red-900 hover:text-red-950"
                      >
                        <RefreshIcon sx={{ fontSize: 13 }} />
                        <span>Retry query</span>
                      </button>
                    )}
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </>
          )}
        </div>

        {/* Input Footer */}
        {isAuthenticated && (
          <ChatInput
            onSendMessage={handleSendMessage}
            disabled={isLoading}
            suggestedPrompts={
              attachedProduct
                ? PRODUCT_SUGGESTED_QUESTIONS
                : messages.length === 0
                ? []
                : [
                    "What's in my bag?",
                    "Recommend sale items",
                  ]
            }
          />
        )}
      </div>
    </div>
  );
};

export default ChatDrawer;
