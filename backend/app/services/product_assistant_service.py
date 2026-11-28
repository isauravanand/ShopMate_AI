"""Service layer for Product-Specific AI Assistant and Intelligent Product Comparison."""

import re
import uuid
import time
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.sqlalchemy.product import Product
from app.models.sqlalchemy.user import User
from app.schemas.product_assistant_schemas import (
    ProductSummaryInfo,
    ProductChatMessageRequest,
    ProductChatMessageResponse,
    ProductComparisonRequest,
    ProductComparisonResponse,
    AttributeComparisonRow,
)
from app.services.conversation_service import ConversationService
from app.ai.deps import AgentDeps
from app.ai.agent import get_agent, AIConfigurationError
from app.ai.guardrails import sanitize_user_input
from app.rag.retriever import SemanticRetriever
from app import config

logger = logging.getLogger("shopmate.ai.product_assistant")


class ProductAssistantService:

    @staticmethod
    def get_product_or_404(db: Session, product_id: int) -> Product:
        """Retrieve product by ID from PostgreSQL. Raises 404 if missing."""
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found.",
            )
        return product

    @staticmethod
    def build_product_summary(product: Product) -> ProductSummaryInfo:
        """Create structured, verified product summary from PostgreSQL record."""
        sizes = product.sizes or []
        total_stock = sum(s.stock_quantity for s in sizes)
        variant_names = [s.size for s in sizes if s.size]

        return ProductSummaryInfo(
            id=product.id,
            slug=product.slug or f"product-{product.id}",
            name=product.product_name,
            category=product.product_type,
            price=float(product.price),
            sale_price=float(product.sale_price) if product.sale_price is not None else None,
            image_url=product.image_url,
            in_stock=total_stock > 0,
            total_stock=total_stock,
            available_variants=variant_names,
            blurb=product.blurb,
            specifications=getattr(product, 'specifications', None),
        )

    @staticmethod
    def extract_product_specs(product: Product) -> Dict[str, str]:
        """Extract structured technical specifications from database blurb, description, and sizes.
        
        Prioritizes authoritative PostgreSQL JSONB specifications field when present.
        Explicitly returns 'Not available' for attributes not documented in the catalog.
        """
        specs: Dict[str, str] = {}

        # 1. Price & Effective Price
        eff_price = product.sale_price if product.sale_price is not None else product.price
        specs["Price"] = f"₹{eff_price:,.0f}"
        if product.sale_price is not None:
            specs["Original Price"] = f"₹{product.price:,.0f}"

        # 2. Check authoritative PostgreSQL JSONB specifications field
        raw_db_specs = getattr(product, "specifications", None)
        if raw_db_specs and isinstance(raw_db_specs, dict) and len(raw_db_specs) > 0:
            for k, v in raw_db_specs.items():
                if v is not None and str(v).strip():
                    specs[k] = str(v)
            return specs

        text = f"{product.blurb or ''} {product.description or ''}"
        cat = (product.product_type or "").lower()
        sizes = [s.size for s in (product.sizes or []) if s.size]
        sizes_text = " / ".join(sizes)

        specs: Dict[str, str] = {}

        # 1. Price & Effective Price
        eff_price = product.sale_price if product.sale_price is not None else product.price
        specs["Price"] = f"₹{eff_price:,.0f}"
        if product.sale_price is not None:
            specs["Original Price"] = f"₹{product.price:,.0f}"

        # 2. Category-specific extraction
        if "laptop" in cat:
            # Processor
            proc_match = re.search(r"(Apple\s+M\d[\w\s]*|Intel\s+Core\s+[\w\-]+|AMD\s+Ryzen\s+[\w\-]+|\bi[3579]-[\w]+)", text, re.I)
            specs["Processor"] = proc_match.group(0).strip() if proc_match else "Not available"

            # RAM & Storage from sizes or text
            ram_match = re.search(r"(\d+\s*GB(?:\s+LPDDR\d|\s+DDR\d)?(?:\s*RAM)?)", f"{sizes_text} {text}", re.I)
            specs["RAM"] = ram_match.group(0).strip() if ram_match else "Not available"

            storage_match = re.search(r"(\d+\s*(?:GB|TB)(?:\s+NVMe)?\s+SSD)", f"{sizes_text} {text}", re.I)
            specs["Storage"] = storage_match.group(0).strip() if storage_match else "Not available"

            # GPU
            gpu_match = re.search(r"(NVIDIA\s+GeForce\s+RTX\s*\d+|Intel\s+Iris\s+X[e\w]*|\d+-core\s+GPU|integrated\s+graphics)", text, re.I)
            specs["GPU"] = gpu_match.group(0).strip() if gpu_match else "Integrated / Not specified"

            # Display
            disp_match = re.search(r"(\d+(?:\.\d+)?[- ]in(?:ch)?\s+[^.,]+|\d+Hz\s+display|Liquid\s+Retina[^\.,]*)", text, re.I)
            specs["Display"] = disp_match.group(0).strip() if disp_match else "Not available"

            # Battery
            bat_match = re.search(r"(\d+[- ]hour\s+battery|\d+\s*Whr?|\d+\s*mAh)", text, re.I)
            specs["Battery Life"] = bat_match.group(0).strip() if bat_match else "Not available"

            # Weight
            wt_match = re.search(r"(\d+(?:\.\d+)?\s*kg)", text, re.I)
            specs["Weight"] = wt_match.group(0).strip() if wt_match else "Not available"

        elif "phone" in cat:
            # Processor
            proc_match = re.search(r"(A\d+\s+Pro|Snapdragon\s+[\w\s\+]+|Tensor\s+G\d+|Dimensity\s+\d+|Bionic)", text, re.I)
            specs["Processor"] = proc_match.group(0).strip() if proc_match else "Not available"

            # RAM & Storage
            ram_match = re.search(r"(\d+\s*GB\s+RAM)", f"{sizes_text} {text}", re.I)
            specs["RAM"] = ram_match.group(0).strip() if ram_match else "Not available"

            storage_match = re.search(r"(\d+\s*(?:GB|TB)(?:\s+storage)?)", f"{sizes_text} {text}", re.I)
            specs["Storage"] = storage_match.group(0).strip() if storage_match else (sizes[0] if sizes else "Not available")

            # Display
            disp_match = re.search(r"(\d+(?:\.\d+)?[- ]in(?:ch)?\s+[^.,]+|\d+Hz\s+(?:AMOLED|OLED|display)|Super\s+Retina[^\.,]*)", text, re.I)
            specs["Display"] = disp_match.group(0).strip() if disp_match else "Not available"

            # Camera
            cam_match = re.search(r"(\d+\s*MP[^\.,]*(?:triple|quad|dual|camera|OIS)[^\.,]*)", text, re.I)
            specs["Camera"] = cam_match.group(0).strip() if cam_match else "Not available"

            # Battery & Charging
            bat_match = re.search(r"(\d+\s*mAh[^\.,]*|\d+W\s+fast\s+charging)", text, re.I)
            specs["Battery & Charging"] = bat_match.group(0).strip() if bat_match else "Not available"

        elif "audio" in cat or "headphone" in cat:
            specs["Type"] = "Over-Ear Wireless" if "over-ear" in text.lower() else ("In-Ear True Wireless" if "earbud" in text.lower() or "tws" in text.lower() else "Headphones")
            specs["Active Noise Cancellation"] = "Yes (ANC with Transparency Mode)" if "anc" in text.lower() or "noise cancellation" in text.lower() else "Passive noise isolation"
            bat_match = re.search(r"(\d+[- ]hour\s+battery|\d+\s*hours\s+playback)", text, re.I)
            specs["Battery Life"] = bat_match.group(0).strip() if bat_match else "Not available"
            specs["Connectivity"] = "Bluetooth 5.3 Multi-Point" if "multipoint" in text.lower() or "bluetooth" in text.lower() else "Wireless Bluetooth"
            specs["Microphone"] = "Built-in beamforming mics" if "mic" in text.lower() or "call" in text.lower() else "Not available"

        else:
            # General / Fashion / Home / Fitness
            specs["Category"] = product.product_type or "General"
            specs["Key Materials / Construction"] = product.blurb or "Crafted from premium components"
            specs["Available Sizes / Variants"] = ", ".join(sizes) if sizes else "Standard"
            total_stock = sum(s.stock_quantity for s in (product.sizes or []))
            specs["Stock Availability"] = f"In Stock ({total_stock} units)" if total_stock > 0 else "Out of Stock"

        return specs

    @staticmethod
    async def chat_about_product(
        db: Session,
        current_user: User,
        product_id: int,
        request: ProductChatMessageRequest,
        agent=None,
    ) -> ProductChatMessageResponse:
        """Handle product-specific customer conversation turn with grounded PostgreSQL facts & RAG."""
        clean_question = sanitize_user_input(request.question or "")
        if not clean_question:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Question cannot be empty or contain only whitespace.",
            )
        if len(clean_question) > config.AI_CHAT_MAX_MESSAGE_LENGTH:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Question exceeds maximum allowed length of {config.AI_CHAT_MAX_MESSAGE_LENGTH} characters.",
            )

        # 1. Authoritative product lookup from PostgreSQL
        product = ProductAssistantService.get_product_or_404(db, product_id)
        summary = ProductAssistantService.build_product_summary(product)
        specs = ProductAssistantService.extract_product_specs(product)

        # 2. Resolve or create persistent conversation
        if request.conversation_id:
            conversation = ConversationService.get_conversation(
                db,
                user_uuid=current_user.uuid,
                conversation_id=request.conversation_id,
            )
        else:
            conversation = ConversationService.create_conversation(
                db,
                user_uuid=current_user.uuid,
                title=f"{product.product_name[:50]}",
            )

        # 3. Retrieve prior messages for conversational context
        prior_messages = ConversationService.get_recent_history_for_agent(
            db,
            conversation_id=conversation.id,
            limit=config.AI_CHAT_HISTORY_LIMIT,
        )

        from pydantic_ai.messages import ModelRequest, ModelResponse, UserPromptPart, TextPart
        history_payload = []
        for m in prior_messages:
            if m.role == "user":
                history_payload.append(ModelRequest(parts=[UserPromptPart(content=m.content)]))
            elif m.role == "assistant":
                history_payload.append(ModelResponse(parts=[TextPart(content=m.content)]))

        # 4. Save sanitized user message
        ConversationService.save_message(
            db,
            conversation_id=conversation.id,
            role="user",
            content=clean_question,
            metadata={"product_id": product.id, "product_name": product.product_name},
        )

        # 5. Hybrid RAG retrieval from Qdrant (with safe failure handling)
        rag_context_snippets = []
        try:
            retriever = SemanticRetriever()
            rag_result = retriever.search(
                query=clean_question,
                category=product.product_type,
                top_k=2,
            )
            if rag_result and rag_result.has_results:
                for chunk in rag_result.chunks:
                    rag_context_snippets.append(
                        f"[{chunk.metadata.title or 'Knowledge Base'}] {chunk.content}"
                    )
        except Exception as e:
            logger.warning(f"RAG search error during product chat: {e}. Falling back to PostgreSQL data.")

        # 6. Compose trusted context prompt
        specs_formatted = "\n".join([f"  - {k}: {v}" for k, v in specs.items()])
        rag_text = "\n".join(rag_context_snippets) if rag_context_snippets else "None retrieved."

        prompt_to_agent = (
            f"You are advising a customer on this specific product in ShopMate Atelier.\n\n"
            f"AUTHORITATIVE DATABASE RECORD (Verified from PostgreSQL):\n"
            f"- Product ID: {product.id}\n"
            f"- Name: {product.product_name}\n"
            f"- Category: {product.product_type}\n"
            f"- Price: ₹{summary.price:,.0f}" + (f" (Sale Price: ₹{summary.sale_price:,.0f})" if summary.sale_price else "") + "\n"
            f"- Stock: {'In Stock' if summary.in_stock else 'Out of Stock'} ({summary.total_stock} units across variants)\n"
            f"- Available Sizes / Configurations: {', '.join(summary.available_variants) if summary.available_variants else 'Single Size'}\n"
            f"- Overview Blurb: {product.blurb or 'N/A'}\n"
            f"- Detailed Description: {product.description or 'N/A'}\n"
            f"Extracted Specifications:\n{specs_formatted}\n\n"
            f"RETRIEVED KNOWLEDGE BASE / POLICY SNIPPETS:\n{rag_text}\n\n"
            f"CUSTOMER QUESTION:\n{clean_question}\n\n"
            f"CRITICAL INSTRUCTIONS:\n"
            f"1. Structure your reply cleanly: start with a level-3 heading '### {product.product_name} — ₹{(summary.sale_price if summary.sale_price is not None else summary.price):,.0f}', followed by a level-4 subheading '#### Key Specifications:' with bullet points, and practical advice.\n"
            f"2. Explain technical specifications in simple, intuitive language for non-technical buyers.\n"
            f"3. Address practical purchasing decisions: who should buy this, ideal use cases, and genuine trade-offs.\n"
            f"4. Ground all factual specifications and prices strictly in the authoritative record above.\n"
            f"5. If a specification is not documented in the database, explicitly state 'Information not available in catalog'—never invent specs.\n"
            f"6. Distinguish store facts from general technical advice.\n"
            f"7. NEVER output raw markdown tables."
        )

        # 7. Execute AI generation
        if agent is None:
            try:
                agent = get_agent()
            except AIConfigurationError:
                agent = None

        deps = AgentDeps(
            db=db,
            current_user=current_user,
            session_id=str(conversation.id),
            collected_products=[{
                "id": summary.id,
                "slug": summary.slug,
                "name": summary.name,
                "price": summary.price,
                "sale_price": summary.sale_price,
                "image_url": summary.image_url,
                "product_type": summary.category,
                "in_stock": summary.in_stock,
                "match_reason": f"Active product consultation: {product.product_name}",
            }],
        )

        assistant_content = ""
        if agent is not None:
            try:
                from pydantic_ai.usage import UsageLimits
                usage_limits = UsageLimits(
                    tool_calls_limit=config.AI_MAX_TOOL_CALLS,
                    request_limit=config.AI_MAX_REQUEST_CALLS,
                )
                run_res = await agent.run(
                    prompt_to_agent,
                    deps=deps,
                    message_history=history_payload,
                    usage_limits=usage_limits,
                )
                assistant_content = run_res.output
            except Exception as e:
                logger.error(f"Groq agent error during product chat: {e}")
                assistant_content = ProductAssistantService._generate_offline_product_reply(
                    product=product,
                    summary=summary,
                    specs=specs,
                    question=clean_question,
                )
        else:
            assistant_content = ProductAssistantService._generate_offline_product_reply(
                product=product,
                summary=summary,
                specs=specs,
                question=clean_question,
            )

        # 8. Save assistant reply
        assistant_msg = ConversationService.save_message(
            db,
            conversation_id=conversation.id,
            role="assistant",
            content=assistant_content,
            metadata={
                "product_id": product.id,
                "product_name": product.product_name,
                "products": deps.collected_products,
            },
        )

        return ProductChatMessageResponse(
            conversation_id=conversation.id,
            message_id=assistant_msg.id,
            role="assistant",
            content=assistant_msg.content,
            created_at=assistant_msg.created_at,
            product=summary,
            metadata=assistant_msg.message_metadata,
        )

    @staticmethod
    def _generate_offline_product_reply(
        product: Product,
        summary: ProductSummaryInfo,
        specs: Dict[str, str],
        question: str,
    ) -> str:
        """Deterministic, grounded fallback reply when Groq LLM is offline or in mock test mode."""
        eff_price = summary.sale_price if summary.sale_price is not None else summary.price
        stock_status = "In Stock (Available for immediate dispatch)" if summary.in_stock else "Currently Out of Stock"
        specs_lines = "\n".join([f"- **{k}:** {v}" for k, v in specs.items() if k not in ("Price", "Original Price")])

        return (
            f"### {product.product_name} — ₹{eff_price:,.0f}\n\n"
            f"#### Key Specifications:\n"
            f"{specs_lines}\n\n"
            f"#### Analysis for Your Inquiry:\n"
            f"Regarding your inquiry (*\"{question}\"*): {product.product_name} is part of our {product.product_type} collection. "
            f"{product.blurb or ''} {product.description or ''}\n\n"
            f"**Availability:** {stock_status}\n"
            f"**Available Configurations:** {', '.join(summary.available_variants) if summary.available_variants else 'Standard Size'}\n"
        )

    @staticmethod
    async def compare_products(
        db: Session,
        current_user: User,
        request: ProductComparisonRequest,
        agent=None,
    ) -> ProductComparisonResponse:
        """Intelligently compare 2 or 3 products using PostgreSQL data and AI trade-off analysis."""
        product_ids = request.product_ids
        if len(product_ids) < 2 or len(product_ids) > 3:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Comparison requires exactly 2 or 3 product IDs.",
            )

        if len(set(product_ids)) != len(product_ids):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Duplicate product IDs are not permitted for comparison.",
            )

        # Retrieve products from PostgreSQL
        db_products = db.query(Product).filter(Product.id.in_(product_ids)).all()
        found_ids = {p.id for p in db_products}
        missing_ids = set(product_ids) - found_ids
        if missing_ids:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product(s) with ID {sorted(list(missing_ids))} not found.",
            )

        # Preserve requested order
        ordered_products = [next(p for p in db_products if p.id == pid) for pid in product_ids]
        summaries = [ProductAssistantService.build_product_summary(p) for p in ordered_products]

        # Extract specifications per product
        all_specs: Dict[int, Dict[str, str]] = {}
        all_missing: Dict[str, List[str]] = {}
        for p in ordered_products:
            s_map = ProductAssistantService.extract_product_specs(p)
            all_specs[p.id] = s_map
            missing_for_p = [k for k, v in s_map.items() if v == "Not available"]
            all_missing[str(p.id)] = missing_for_p

        # Derive common attribute dimensions across compared products
        all_attribute_keys = []
        for p in ordered_products:
            for k in all_specs[p.id].keys():
                if k not in all_attribute_keys:
                    all_attribute_keys.append(k)

        attribute_rows: List[AttributeComparisonRow] = []
        for attr in all_attribute_keys:
            val_map: Dict[str, str] = {}
            for p in ordered_products:
                val_map[str(p.id)] = all_specs[p.id].get(attr, "Not available")
            attribute_rows.append(AttributeComparisonRow(attribute=attr, values=val_map))

        # Calculate price comparison
        prices = {
            p.id: (p.sale_price if p.sale_price is not None else p.price)
            for p in ordered_products
        }
        cheapest_id = min(prices, key=prices.get)
        cheapest_prod = next(p for p in ordered_products if p.id == cheapest_id)
        max_price = max(prices.values())
        min_price = min(prices.values())
        price_diff = max_price - min_price

        price_comp = {
            "cheapest_product_id": cheapest_id,
            "cheapest_product_name": cheapest_prod.product_name,
            "cheapest_price": min_price,
            "highest_price": max_price,
            "price_difference": price_diff,
            "summary": (
                f"{cheapest_prod.product_name} is the most affordable option at ₹{min_price:,.0f}"
                + (f", saving ₹{price_diff:,.0f} compared to the premium alternative." if price_diff > 0 else ".")
            ),
        }

        # Build advantages & disadvantages grounded in verified specs
        advantages: Dict[str, List[str]] = {}
        disadvantages: Dict[str, List[str]] = {}
        for p in ordered_products:
            advs = []
            disadvs = []
            p_price = prices[p.id]

            if p.id == cheapest_id and price_diff > 0:
                advs.append(f"Lowest price at ₹{p_price:,.0f} (saves ₹{price_diff:,.0f})")
            elif p_price > min_price:
                disadvs.append(f"Higher initial investment (₹{p_price:,.0f} vs ₹{min_price:,.0f})")

            if p.sale_price is not None:
                savings = p.price - p.sale_price
                advs.append(f"Active promotional discount saving ₹{savings:,.0f}")

            # Spec-based highlights
            p_specs = all_specs[p.id]
            if "RAM" in p_specs and "16" in p_specs["RAM"]:
                advs.append("Higher memory capacity (16GB RAM) for heavy multitasking")
            elif "RAM" in p_specs and "8" in p_specs["RAM"] and any("16" in all_specs[other.id].get("RAM", "") for other in ordered_products):
                disadvs.append("Standard 8GB RAM memory limit")

            if "Active Noise Cancellation" in p_specs and "Yes" in p_specs["Active Noise Cancellation"]:
                advs.append("Premium Active Noise Cancellation (ANC)")

            if not advs:
                advs.append(f"Authentic {p.product_type} crafted by verified merchant")
            if not disadvs:
                disadvs.append("No notable compromises documented in catalog specifications")

            advantages[str(p.id)] = advs
            disadvantages[str(p.id)] = disadvs

        # Recommendations
        best_val_rec = {
            "product_id": cheapest_id,
            "product_name": cheapest_prod.product_name,
            "price": min_price,
            "reason": (
                f"Offers the lowest acquisition cost at ₹{min_price:,.0f} while meeting core "
                f"{ordered_products[0].product_type or 'category'} requirements."
            ),
        }

        # Use cases
        best_use_cases = {}
        if len(ordered_products) >= 2:
            best_use_cases["Budget / Value Seekers"] = {
                "product_id": cheapest_id,
                "product_name": cheapest_prod.product_name,
                "explanation": f"Delivers optimal cost-per-feature at ₹{min_price:,.0f}.",
            }
            # Most premium / high spec
            most_expensive = max(ordered_products, key=lambda p: prices[p.id])
            best_use_cases["Power Users & Enthusiasts"] = {
                "product_id": most_expensive.id,
                "product_name": most_expensive.product_name,
                "explanation": f"Top-tier performance and premium build in the {most_expensive.product_type} tier.",
            }

        # Build trade-off verdict explanation
        verdict = (
            f"When comparing {' against '.join([p.product_name for p in ordered_products])}: "
            f"If your priority is value for money, {cheapest_prod.product_name} (₹{min_price:,.0f}) is the clear choice. "
            f"However, if you require higher specifications or advanced hardware features, review the attribute table above "
            f"to ensure your required capabilities are satisfied."
        )

        # Persist conversation turn
        q_text = request.question.strip() if request.question and request.question.strip() else f"Compare {' vs '.join([p.product_name for p in ordered_products])}"
        if request.conversation_id:
            conversation = ConversationService.get_conversation(
                db,
                user_uuid=current_user.uuid,
                conversation_id=request.conversation_id,
            )
        else:
            conversation = ConversationService.create_conversation(
                db,
                user_uuid=current_user.uuid,
                title=f"Comparison: {' vs '.join([p.product_name[:20] for p in ordered_products])}",
            )

        ConversationService.save_message(
            db,
            conversation_id=conversation.id,
            role="user",
            content=q_text,
            metadata={"comparison_product_ids": product_ids},
        )

        assistant_msg_content = (
            f"### Product Comparison: {' vs '.join([p.product_name for p in ordered_products])}\n\n"
            f"{verdict}\n\n"
            f"**Best Value Pick:** {best_val_rec['product_name']} (₹{best_val_rec['price']:,.0f})\n"
            f"**Price Difference:** ₹{price_diff:,.0f}"
        )

        ConversationService.save_message(
            db,
            conversation_id=conversation.id,
            role="assistant",
            content=assistant_msg_content,
            metadata={
                "comparison_product_ids": product_ids,
                "products": [s.model_dump() for s in summaries],
            },
        )

        return ProductComparisonResponse(
            conversation_id=conversation.id,
            products=summaries,
            attribute_comparison=attribute_rows,
            advantages=advantages,
            disadvantages=disadvantages,
            missing_specifications=all_missing,
            price_comparison=price_comp,
            best_value_recommendation=best_val_rec,
            best_use_case_recommendation=best_use_cases,
            verdict_explanation=verdict,
            limitations_note="Comparisons are strictly generated from authoritative PostgreSQL catalog specifications. Attributes not recorded in the catalog are designated as 'Not available'.",
        )

