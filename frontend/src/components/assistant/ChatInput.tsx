import React, { useState, useRef, useEffect, KeyboardEvent } from "react";
import ArrowUpwardIcon from "@mui/icons-material/ArrowUpward";

interface ChatInputProps {
  onSendMessage: (message: string) => void;
  disabled?: boolean;
  placeholder?: string;
  suggestedPrompts?: string[];
}

export const ChatInput: React.FC<ChatInputProps> = ({
  onSendMessage,
  disabled = false,
  placeholder = "Ask for style advice, catalog recommendations, or bag updates...",
  suggestedPrompts = [
    "Recommend outerwear under $300",
    "Show me white casual sneakers",
    "What is in my shopping bag?",
  ],
}) => {
  const [text, setText] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-resize textarea height
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 120)}px`;
    }
  }, [text]);

  const handleSubmit = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const clean = text.trim();
    if (!clean || disabled) return;

    onSendMessage(clean);
    setText("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const charCount = text.length;
  const isNearLimit = charCount > 3500;

  return (
    <div className="w-full bg-white border-t border-gray-100 p-3 sm:p-4">
      {/* Quick Prompts */}
      {suggestedPrompts.length > 0 && (
        <div className="mb-2.5 flex items-center gap-1.5 overflow-x-auto scrollbar-none pb-1">
          {suggestedPrompts.map((prompt, idx) => (
            <button
              key={idx}
              type="button"
              disabled={disabled}
              onClick={() => onSendMessage(prompt)}
              className="text-[11px] whitespace-nowrap bg-gray-50 hover:bg-gray-100 text-gray-700 hover:text-black border border-gray-200/80 rounded-full px-3 py-1 transition-all disabled:opacity-50"
            >
              {prompt}
            </button>
          ))}
        </div>
      )}

      {/* Input Box */}
      <form onSubmit={handleSubmit} className="relative flex items-end bg-gray-50 border border-gray-200 rounded-xl focus-within:border-black focus-within:bg-white transition-all shadow-inner">
        <textarea
          ref={textareaRef}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={disabled}
          placeholder={placeholder}
          rows={1}
          maxLength={4000}
          className="w-full resize-none bg-transparent py-3 pl-3.5 pr-12 text-[13px] text-gray-900 placeholder-gray-400 focus:outline-none max-h-32 leading-relaxed"
        />

        {/* Send Button */}
        <div className="absolute right-2 bottom-2">
          <button
            type="submit"
            disabled={disabled || !text.trim()}
            className={`w-8 h-8 rounded-lg flex items-center justify-center transition-all ${
              disabled || !text.trim()
                ? "bg-gray-200 text-gray-400 cursor-not-allowed"
                : "bg-black text-white hover:bg-gray-800 shadow-sm"
            }`}
            aria-label="Send message"
          >
            <ArrowUpwardIcon sx={{ fontSize: 16 }} />
          </button>
        </div>
      </form>

      {/* Character Counter & Keyboard Hint */}
      <div className="mt-1.5 flex items-center justify-between text-[10px] text-gray-400 px-1 font-light">
        <span>Enter to send &bull; Shift+Enter for newline</span>
        {charCount > 200 && (
          <span className={isNearLimit ? "text-amber-600 font-medium" : ""}>
            {charCount}/4000
          </span>
        )}
      </div>
    </div>
  );
};

export default ChatInput;
