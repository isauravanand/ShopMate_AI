import React from "react";

interface TypingIndicatorProps {
  statusText?: string;
}

export const TypingIndicator: React.FC<TypingIndicatorProps> = ({
  statusText = "ShopMate Concierge is browsing the catalog...",
}) => {
  return (
    <div className="flex items-start gap-3 my-3 px-1 animate-fadeIn">
      {/* Atelier Monogram Avatar */}
      <div className="w-8 h-8 rounded-full bg-black text-white flex items-center justify-center text-[10px] font-semibold tracking-wider flex-shrink-0 shadow-sm">
        SM
      </div>

      {/* Typing Bubble */}
      <div className="bg-gray-50 border border-gray-100 rounded-2xl rounded-tl-sm px-4 py-3 shadow-sm max-w-[85%]">
        <div className="flex items-center gap-1.5 mb-1">
          <span className="w-1.5 h-1.5 rounded-full bg-gray-500 animate-bounce [animation-delay:-0.3s]" />
          <span className="w-1.5 h-1.5 rounded-full bg-gray-500 animate-bounce [animation-delay:-0.15s]" />
          <span className="w-1.5 h-1.5 rounded-full bg-gray-500 animate-bounce" />
        </div>
        <p className="text-[11px] text-gray-500 font-medium tracking-wide">
          {statusText}
        </p>
      </div>
    </div>
  );
};

export default TypingIndicator;
