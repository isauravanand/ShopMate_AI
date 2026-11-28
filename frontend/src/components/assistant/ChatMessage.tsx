import React from "react";
import ProductRecommendationCard, { RecommendedProduct } from "./ProductRecommendationCard";
import ShoppingBagOutlinedIcon from "@mui/icons-material/ShoppingBagOutlined";
import SparklesIcon from "@mui/icons-material/AutoAwesomeOutlined";

export interface ChatMessageItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
  metadata?: Record<string, any> | null;
}

interface ChatMessageProps {
  message: ChatMessageItem;
  onProductAddedToCart?: () => void;
}

const renderInline = (text: string): React.ReactNode => {
  // Matches bold (**...**), code (`...`), and italic (*...*)
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g);
  return parts.map((part, index) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length >= 4) {
      return (
        <strong key={index} className="font-semibold text-gray-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length >= 2) {
      return (
        <code
          key={index}
          className="bg-gray-100 text-gray-800 px-1 py-0.5 rounded text-[11px] font-mono"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length >= 2) {
      return (
        <em key={index} className="italic text-gray-700">
          {part.slice(1, -1)}
        </em>
      );
    }
    return part;
  });
};

export const FormattedMessageContent: React.FC<{ content: string; isUser: boolean }> = ({
  content,
  isUser,
}) => {
  if (isUser) {
    return <div className="whitespace-pre-wrap">{content}</div>;
  }

  const lines = content.split("\n");
  const blocks: React.ReactNode[] = [];
  let currentList: string[] = [];
  let currentTable: string[] = [];

  const flushList = () => {
    if (currentList.length > 0) {
      const items = [...currentList];
      blocks.push(
        <ul
          key={`list-${blocks.length}`}
          className="my-2 space-y-1.5 pl-1 list-none"
        >
          {items.map((item, idx) => {
            // Check for structured specification pair: **Key:** Value or **Key**: Value
            const kvMatch = item.match(/^\*\*([^*]+)\*\*[:\s]+(.*)$/);
            if (kvMatch) {
              const [, k, v] = kvMatch;
              return (
                <li
                  key={idx}
                  className="text-[12.5px] leading-relaxed flex items-start gap-1.5 text-gray-700"
                >
                  <span className="font-semibold text-gray-900 shrink-0">
                    {k}:
                  </span>
                  <span className="text-gray-600">{renderInline(v)}</span>
                </li>
              );
            }
            return (
              <li
                key={idx}
                className="text-gray-700 text-[12.5px] leading-relaxed flex items-start gap-1.5"
              >
                <span className="text-gray-400 select-none mr-1">•</span>
                <span>{renderInline(item)}</span>
              </li>
            );
          })}
        </ul>
      );
      currentList = [];
    }
  };

  const flushTable = () => {
    if (currentTable.length > 0) {
      const tableLines = [...currentTable];
      currentTable = [];
      const parsedRows = tableLines
        .filter((l) => !/^\|[\s\-:|]+\|?$/.test(l.trim()))
        .map((l) => {
          let cleaned = l.trim();
          if (cleaned.startsWith("|")) cleaned = cleaned.slice(1);
          if (cleaned.endsWith("|") || cleaned.endsWith("I") || cleaned.endsWith("l")) {
            cleaned = cleaned.slice(0, -1);
          }
          return cleaned.split("|").map((c) => c.trim());
        });

      if (parsedRows.length > 0) {
        const rawHeaders = parsedRows[0];
        const bodyRows = parsedRows.slice(1);

        const lowerHeaders = rawHeaders.map((h) => h.toLowerCase());
        const hasProductEntity = lowerHeaders.some((h) =>
          [
            "laptop",
            "product",
            "item",
            "phone",
            "smartphone",
            "device",
            "apparel",
            "shoe",
            "model",
            "watch",
            "headphone",
          ].some((term) => h.includes(term))
        );
        const hasProductContext = lowerHeaders.some((h) =>
          ["specs", "spec", "price", "why", "feature", "cost", "match"].some((term) =>
            h.includes(term)
          )
        );
        const isProductTable =
          hasProductEntity ||
          (hasProductContext &&
            lowerHeaders.some((h) =>
              ["laptop", "product", "item", "phone", "shoe", "title"].some((t) =>
                h.includes(t)
              )
            ));

        // If the table represents product recommendations, convert each row into a structured card
        if (isProductTable && bodyRows.length > 0) {
          const numIdx = lowerHeaders.findIndex(
            (h) => h === "#" || h.includes("no") || h.includes("item")
          );
          const nameIdx = lowerHeaders.findIndex(
            (h) =>
              h.includes("laptop") ||
              h.includes("product") ||
              h.includes("name") ||
              h.includes("item") ||
              h.includes("title") ||
              h.includes("model")
          );
          const priceIdx = lowerHeaders.findIndex(
            (h) => h.includes("price") || h.includes("cost") || h.includes("₹")
          );
          const specsIdx = lowerHeaders.findIndex(
            (h) => h.includes("spec") || h.includes("feature")
          );
          const whyIdx = lowerHeaders.findIndex(
            (h) => h.includes("why") || h.includes("reason") || h.includes("match")
          );

          blocks.push(
            <div key={`product-cards-${blocks.length}`} className="my-3 space-y-3">
              {bodyRows.map((row, rIdx) => {
                const itemNum =
                  numIdx >= 0 ? row[numIdx]?.replace(/\*/g, "").trim() : `${rIdx + 1}`;
                const name =
                  nameIdx >= 0
                    ? row[nameIdx]?.replace(/\*/g, "").trim()
                    : `Product ${rIdx + 1}`;
                const rawPrice =
                  priceIdx >= 0 ? row[priceIdx]?.replace(/\*/g, "").trim() : "";
                const rawSpecs = specsIdx >= 0 ? row[specsIdx] : "";
                const rawWhy =
                  whyIdx >= 0 ? row[whyIdx]?.replace(/\*/g, "").trim() : "";

                // Split specs by bullet points, newlines, semicolons, or HTML breaks
                const specItems = rawSpecs
                  ? rawSpecs
                      .split(/[•\n;]|<br\s*\/?>/i)
                      .map((s) => s.trim())
                      .filter((s) => s.length > 1)
                  : [];

                const hasValidPrice =
                  Boolean(rawPrice) &&
                  !["n/a", "none", "null", "-", "not available"].includes(
                    rawPrice.toLowerCase()
                  );

                return (
                  <div
                    key={`prod-card-${rIdx}`}
                    className="p-3.5 rounded-xl border border-gray-200/90 bg-white shadow-xs hover:border-gray-300 transition-all"
                  >
                    {/* Header: Product Name + Price */}
                    <div className="flex items-start justify-between gap-2 pb-2 border-b border-gray-100">
                      <h3 className="text-[13.5px] font-bold text-gray-900 leading-snug">
                        {itemNum ? `${itemNum}. ` : ""}
                        {name}
                      </h3>
                      {hasValidPrice && (
                        <span className="shrink-0 bg-violet-900 text-violet-100 text-[11px] font-semibold px-2.5 py-0.5 rounded-full shadow-2xs border border-violet-700/40">
                          {rawPrice.startsWith("₹") ? rawPrice : `₹${rawPrice}`}
                        </span>
                      )}
                    </div>

                    {/* Subheading: Key Specifications */}
                    {specItems.length > 0 && (
                      <div className="mt-2.5">
                        <h4 className="text-[10.5px] font-bold uppercase tracking-wider text-violet-700 mb-1 flex items-center gap-1.5">
                          <span className="w-1.5 h-1.5 rounded-full bg-violet-600 inline-block" />
                          <span>Key Specifications</span>
                        </h4>
                        <ul className="space-y-1 pl-3.5 list-disc marker:text-gray-400">
                          {specItems.map((spec, sIdx) => (
                            <li
                              key={sIdx}
                              className="text-[12px] text-gray-700 leading-relaxed"
                            >
                              {renderInline(spec)}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {/* Subheading: Why It Matches */}
                    {rawWhy && (
                      <div className="mt-2.5 pt-2 border-t border-gray-100/80">
                        <h4 className="text-[10.5px] font-bold uppercase tracking-wider text-emerald-700 mb-0.5 flex items-center gap-1.5">
                          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 inline-block" />
                          <span>Why It Matches</span>
                        </h4>
                        <p className="text-[12px] text-gray-600 leading-relaxed">
                          {renderInline(rawWhy)}
                        </p>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          );
          return;
        }

        // Standard Table fallback
        blocks.push(
          <div
            key={`table-${blocks.length}`}
            className="overflow-x-auto my-3 rounded-lg border border-gray-200"
          >
            <table className="min-w-full text-xs divide-y divide-gray-200 text-left">
              <thead className="bg-gray-50">
                <tr>
                  {rawHeaders.map((h, i) => (
                    <th
                      key={i}
                      className="px-3 py-2 font-semibold text-gray-900 uppercase tracking-wider text-[11px]"
                    >
                      {renderInline(h)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100 bg-white">
                {bodyRows.map((row, rIdx) => (
                  <tr
                    key={rIdx}
                    className={rIdx % 2 === 0 ? "bg-white" : "bg-gray-50/50"}
                  >
                    {row.map((cell, cIdx) => (
                      <td key={cIdx} className="px-3 py-2 text-gray-700 text-[12px]">
                        {renderInline(cell)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
      }
    }
  };

  for (let i = 0; i < lines.length; i++) {
    const rawLine = lines[i];
    const trimmed = rawLine.trim();

    // Check for table line (including lines ending with typos like I or l)
    if (
      trimmed.startsWith("|") &&
      (trimmed.endsWith("|") ||
        trimmed.endsWith("I") ||
        trimmed.endsWith("l") ||
        trimmed.split("|").length >= 3)
    ) {
      flushList();
      currentTable.push(trimmed);
      continue;
    } else {
      flushTable();
    }

    // Check for list items
    if (/^[-*•]\s+/.test(trimmed)) {
      currentList.push(trimmed.replace(/^[-*•]\s+/, ""));
      continue;
    } else {
      flushList();
    }

    // Headings (Level 3 or bold product title lines like "1. Acer Aspire 5 Slim — ₹37,990")
    const isH3 = trimmed.startsWith("### ");
    const isBoldProductHeading =
      !isH3 &&
      /^(?:\d+\.|\*\*\d+\.\*\*)\s+\*?\*?([^*—–-]+)\*?\*?\s*[—–-]\s*(₹?[\d,]+)/.test(
        trimmed
      );

    if (isH3 || isBoldProductHeading) {
      const headingRaw = isH3 ? trimmed.replace(/^###\s+/, "") : trimmed;
      // Check if heading has a price separated by '—', '-', or ':' (e.g. "1. Acer Aspire 5 Slim — ₹37,990")
      const priceSplit = headingRaw.split(/\s+[—–-]\s+(₹?[\d,]+)/);
      if (priceSplit.length >= 2) {
        const titlePart = priceSplit[0].replace(/\*\*/g, "").trim();
        const pricePart = priceSplit[1].replace(/\*\*/g, "").trim();
        const formattedPrice = pricePart.startsWith("₹") ? pricePart : `₹${pricePart}`;
        blocks.push(
          <div
            key={`h3-${blocks.length}`}
            className="mt-4 mb-2.5 pt-3 border-t border-violet-100/70 first:border-t-0 first:pt-0"
          >
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-[14px] font-bold text-gray-950 tracking-tight flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-violet-600 inline-block shrink-0" />
                {renderInline(titlePart)}
              </h3>
              <span className="shrink-0 bg-violet-900 text-violet-100 text-[11px] font-semibold px-2.5 py-0.5 rounded-full shadow-2xs border border-violet-700/40">
                {formattedPrice}
              </span>
            </div>
          </div>
        );
      } else {
        blocks.push(
          <h3
            key={`h3-${blocks.length}`}
            className="text-[14px] font-bold text-gray-950 mt-4 mb-2 pt-2.5 border-t border-violet-100/70 first:border-t-0 first:pt-0"
          >
            {renderInline(headingRaw)}
          </h3>
        );
      }
      continue;
    }

    // Subheadings (Level 4 or standalone bold tags like "**Key Specifications:**")
    const isH4 = trimmed.startsWith("#### ");
    const isBoldSubheader =
      !isH4 &&
      /^\*\*(?:Key\s+)?(?:Specifications?|Features?|Why\s+(?:It\s+)?Matches?|Availability|Stock):?\*\*$/i.test(
        trimmed
      );

    if (isH4 || isBoldSubheader) {
      const subRaw = isH4
        ? trimmed.replace(/^####\s+/, "")
        : trimmed.replace(/^\*\*|\*\*$/g, "").replace(/:$/, "").trim();
      const isSpecSub = /spec|feature/i.test(subRaw);
      const isWhySub = /why|reason|match/i.test(subRaw);
      const isAvailSub = /avail|stock/i.test(subRaw);

      let colorClass = "text-violet-700";
      let dotColor = "bg-violet-600";
      if (isSpecSub) {
        colorClass = "text-violet-700";
        dotColor = "bg-violet-600";
      } else if (isWhySub) {
        colorClass = "text-emerald-700";
        dotColor = "bg-emerald-500";
      } else if (isAvailSub) {
        colorClass = "text-amber-700";
        dotColor = "bg-amber-500";
      }

      blocks.push(
        <h4
          key={`h4-${blocks.length}`}
          className={`text-[11px] font-bold uppercase tracking-wider ${colorClass} mt-2.5 mb-1.5 flex items-center gap-1.5`}
        >
          <span className={`w-1.5 h-1.5 rounded-full ${dotColor} inline-block shrink-0`} />
          <span>{renderInline(subRaw)}</span>
        </h4>
      );
      continue;
    }

    if (trimmed.startsWith("## ")) {
      blocks.push(
        <h2
          key={`h2-${blocks.length}`}
          className="text-[15px] font-bold text-gray-950 mt-4 mb-2"
        >
          {renderInline(trimmed.replace(/^##\s+/, ""))}
        </h2>
      );
      continue;
    }

    if (trimmed.startsWith("# ")) {
      blocks.push(
        <h1
          key={`h1-${blocks.length}`}
          className="text-[16px] font-bold text-gray-950 mt-4 mb-2"
        >
          {renderInline(trimmed.replace(/^#\s+/, ""))}
        </h1>
      );
      continue;
    }

    // Empty lines
    if (!trimmed) {
      continue;
    }

    // Normal paragraph
    blocks.push(
      <p
        key={`p-${blocks.length}`}
        className="my-1.5 text-[13px] leading-relaxed text-gray-800"
      >
        {renderInline(trimmed)}
      </p>
    );
  }

  flushList();
  flushTable();

  return <div className="space-y-1">{blocks}</div>;
};

export const ChatMessage: React.FC<ChatMessageProps> = ({
  message,
  onProductAddedToCart,
}) => {
  const isUser = message.role === "user";

  const formattedTime = (() => {
    try {
      const date = new Date(message.created_at);
      return date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    } catch {
      return "";
    }
  })();

  // Extract products if structured in metadata
  const recommendedProducts: RecommendedProduct[] = (() => {
    if (!message.metadata) return [];
    if (Array.isArray(message.metadata.products)) return message.metadata.products;
    if (Array.isArray(message.metadata.recommendations)) return message.metadata.recommendations;
    return [];
  })();

  // Check if message indicates a successful cart action
  const isCartConfirmation =
    !isUser &&
    (message.content.toLowerCase().includes("added") ||
      message.content.toLowerCase().includes("bag total:") ||
      message.content.toLowerCase().includes("shopping bag has been cleared") ||
      message.content.toLowerCase().includes("removed from your shopping bag"));

  return (
    <div
      className={`flex flex-col my-3.5 px-1 animate-fadeIn ${
        isUser ? "items-end" : "items-start"
      }`}
    >
      {/* Role Tag & Timestamp */}
      <div className="flex items-center gap-2 mb-1 px-1">
        {!isUser && (
          <span className="flex items-center gap-1 text-[10px] uppercase tracking-wider font-semibold text-violet-700">
            <SparklesIcon sx={{ fontSize: 11 }} className="text-violet-600" />
            <span>ShopMate Concierge</span>
          </span>
        )}
        <span className="text-[10px] text-gray-400 font-light">{formattedTime}</span>
      </div>

      {/* Message Bubble Container */}
      <div
        className={`relative max-w-[88%] sm:max-w-[80%] rounded-2xl px-4 py-3.5 text-[13px] leading-relaxed transition-all shadow-sm ${
          isUser
            ? "bg-gradient-to-br from-violet-800 via-purple-800 to-indigo-900 text-white rounded-tr-sm shadow-md selection:bg-violet-300 selection:text-violet-950"
            : "bg-white text-gray-800 border border-violet-100/80 rounded-tl-sm shadow-xs"
        }`}
      >
        {/* Cart Action Success Banner */}
        {isCartConfirmation && (
          <div className="mb-2.5 pb-2 border-b border-gray-100 flex items-center gap-2 text-green-800 text-[11px] font-medium tracking-wide">
            <span className="w-5 h-5 rounded-full bg-green-50 flex items-center justify-center text-green-700">
              <ShoppingBagOutlinedIcon sx={{ fontSize: 13 }} />
            </span>
            <span>Shopping Bag Updated</span>
          </div>
        )}

        {/* Message Content Formatted */}
        <FormattedMessageContent content={message.content} isUser={isUser} />

        {/* Embedded Structured Product Cards */}
        {recommendedProducts.length > 0 && (
          <div className="mt-3.5 pt-3 border-t border-gray-100 flex flex-col gap-2">
            <p className="text-[10px] uppercase tracking-widest text-gray-400 font-medium">
              Featured Selections
            </p>
            {recommendedProducts.map((p) => (
              <ProductRecommendationCard
                key={p.id}
                product={p}
                onAddedToCart={onProductAddedToCart}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default ChatMessage;
