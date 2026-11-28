import React from "react";
import { render, screen } from "@testing-library/react";
import ChatMessage, { FormattedMessageContent } from "../ChatMessage";

describe("ChatMessage & FormattedMessageContent Markdown Transformer", () => {
  test("1. Renders normal product recommendation table as structured cards", () => {
    const tableMarkdown = `
| # | Laptop | Sale Price (₹) | Key Specs | Why it matches |
|---|---|---|---|---|
| **1** | **Acer Aspire 5 Slim** | **37,990** | • 13th Gen Intel Core i3 • 8GB RAM / 512GB SSD • Wi-Fi 6E | Solid SSD and great value |
| **2** | **Lenovo IdeaPad Slim 3** | **38,990** | • Intel Core i3 • 8GB LPDDR5 / 512GB SSD | Fast memory and lightweight |
`;

    render(<FormattedMessageContent content={tableMarkdown} isUser={false} />);

    expect(screen.getByText(/Acer Aspire 5 Slim/i)).toBeInTheDocument();
    expect(screen.getByText(/Lenovo IdeaPad Slim 3/i)).toBeInTheDocument();
    expect(screen.getByText(/₹37,990/i)).toBeInTheDocument();
    expect(screen.getByText(/₹38,990/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Key Specifications/i).length).toBe(2);
    expect(screen.getByText(/Solid SSD and great value/i)).toBeInTheDocument();
  });

  test("2. Handles missing product prices cleanly without broken badges", () => {
    const missingPriceMarkdown = `
| Product | Price | Key Specs |
|---|---|---|
| Premium Wool Overcoat | N/A | • 100% Virgin Wool • Hand-stitched lapels |
`;

    render(<FormattedMessageContent content={missingPriceMarkdown} isUser={false} />);

    expect(screen.getByText(/Premium Wool Overcoat/i)).toBeInTheDocument();
    expect(screen.queryByText(/₹N\/A/i)).not.toBeInTheDocument();
    expect(screen.getByText(/100% Virgin Wool/i)).toBeInTheDocument();
  });

  test("3. Handles multiline specifications with bullets or break tags", () => {
    const multilineMarkdown = `
| Product | Price | Specifications |
|---|---|---|
| UltraBook X1 | ₹64,990 | • 16GB RAM<br>• 1TB NVMe SSD<br>• 14-inch OLED 120Hz |
`;

    render(<FormattedMessageContent content={multilineMarkdown} isUser={false} />);

    expect(screen.getByText(/UltraBook X1/i)).toBeInTheDocument();
    expect(screen.getByText(/16GB RAM/i)).toBeInTheDocument();
    expect(screen.getByText(/1TB NVMe SSD/i)).toBeInTheDocument();
    expect(screen.getByText(/14-inch OLED 120Hz/i)).toBeInTheDocument();
  });

  test("4. Handles tables containing missing columns gracefully", () => {
    const minimalTable = `
| Product | Key Specs |
|---|---|
| Minimalist Desk Lamp | • Dimmable LED • Touch controls |
`;

    render(<FormattedMessageContent content={minimalTable} isUser={false} />);

    expect(screen.getByText(/Minimalist Desk Lamp/i)).toBeInTheDocument();
    expect(screen.getByText(/Dimmable LED/i)).toBeInTheDocument();
  });

  test("5. Renders ordinary non-product Markdown tables as HTML table", () => {
    const policyTable = `
| Policy Section | Standard Window | Extended Holiday |
|---|---|---|
| Returns | 30 Days | 60 Days |
| Warranty | 1 Year | 2 Years |
`;

    const { container } = render(<FormattedMessageContent content={policyTable} isUser={false} />);

    const tableEl = container.querySelector("table");
    expect(tableEl).toBeInTheDocument();
    expect(screen.getByText(/Policy Section/i)).toBeInTheDocument();
    expect(screen.getByText(/30 Days/i)).toBeInTheDocument();
    expect(screen.getByText(/1 Year/i)).toBeInTheDocument();
  });

  test("6. Renders historical assistant messages with headings and specs", () => {
    const message = {
      id: "msg-123",
      role: "assistant" as const,
      content: `### 1. Sony WH-1000XM5 — ₹29,990\n#### Key Specifications:\n- **Battery:** 30 hours\n- **Noise Cancelling:** Dual Processors\n#### Why It Matches:\nIndustry-leading ANC.`,
      created_at: new Date().toISOString(),
    };

    render(<ChatMessage message={message} />);

    expect(screen.getByText(/Sony WH-1000XM5/i)).toBeInTheDocument();
    expect(screen.getByText(/₹29,990/i)).toBeInTheDocument();
    expect(screen.getByText(/Key Specifications/i)).toBeInTheDocument();
    expect(screen.getByText(/30 hours/i)).toBeInTheDocument();
    expect(screen.getByText(/Industry-leading ANC/i)).toBeInTheDocument();
  });

  test("7. Handles malformed table syntax with pipe typos (e.g. trailing 'I')", () => {
    const malformedTable = `
| # | Laptop | Sale Price (₹) | Key Specs | Why it matches |
|---|---|---|---|---|
| **1** | Dell Inspiron 15 | 46,990 | • 16 GB RAM • 512 GB SSD | Great multitasking I
`;

    render(<FormattedMessageContent content={malformedTable} isUser={false} />);

    expect(screen.getByText(/Dell Inspiron 15/i)).toBeInTheDocument();
    expect(screen.getByText(/46,990/i)).toBeInTheDocument();
  });
});
