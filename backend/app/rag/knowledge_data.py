"""Store policies, FAQs, warranties, and shopping guides for ingestion.

IMPORTANT NOTICE:
All policies in this dataset are DEMO / UNVERIFIED guidelines created for testing and demonstration.
They have not been verified against official merchant terms of service and must be disclosed as such.
"""

from typing import List, Dict, Any
from app.rag.schemas import DocumentType

DEMO_DISCLAIMER = (
    "[NOTICE: DEMO / UNVERIFIED POLICY — This is a sample draft for demonstration purposes "
    "and has not been verified with official merchant operations. Please contact customer support "
    "for confirmed store rules.]\n\n"
)

STORE_KNOWLEDGE_DOCS: List[Dict[str, Any]] = [
    {
        "document_id": "policy_returns_30day",
        "document_type": DocumentType.STORE_POLICY.value,
        "title": "[DEMO / UNVERIFIED] ShopMate 30-Day Return Policy",
        "source": "ShopMate Store Return Policy v2.4 (UNVERIFIED_DEMO)",
        "category": "Returns",
        "is_verified": False,
        "verification_status": "DEMO_UNVERIFIED",
        "content": (
            DEMO_DISCLAIMER
            + "ShopMate 30-Day Return Policy:\n"
            "Customers may return items within 30 days of delivery for a full refund or exchange. "
            "Items must be in original condition, unworn, unwashed, and with all original tags attached. "
            "Footwear must be returned in the original shoebox without shipping labels affixed directly to the box. "
            "Final sale items, personalized goods, and intimate apparel cannot be returned or exchanged. "
            "Return shipping is complimentary for registered ShopMate account members within the continental US."
        ),
    },
    {
        "document_id": "policy_refunds_processing",
        "document_type": DocumentType.STORE_POLICY.value,
        "title": "[DEMO / UNVERIFIED] Refund Timeline and Payment Methods",
        "source": "ShopMate Billing and Refund Policy v1.8 (UNVERIFIED_DEMO)",
        "category": "Refunds",
        "is_verified": False,
        "verification_status": "DEMO_UNVERIFIED",
        "content": (
            DEMO_DISCLAIMER
            + "Refund Processing and Timelines:\n"
            "Once our fulfillment center inspects and approves your returned item (typically within 48 hours of receipt), "
            "your refund will be issued to your original payment method. "
            "Credit card refunds generally take 3 to 5 business days to appear on your bank statement. "
            "If you paid via gift card or store credit, the funds are reloaded immediately upon return approval. "
            "Shipping fees on original orders are non-refundable unless the return is due to a fulfillment error or damaged merchandise."
        ),
    },
    {
        "document_id": "policy_shipping_options",
        "document_type": DocumentType.STORE_POLICY.value,
        "title": "[DEMO / UNVERIFIED] Shipping Options, Rates, and Delivery Times",
        "source": "ShopMate Logistics and Shipping Policy v3.1 (UNVERIFIED_DEMO)",
        "category": "Shipping",
        "is_verified": False,
        "verification_status": "DEMO_UNVERIFIED",
        "content": (
            DEMO_DISCLAIMER
            + "ShopMate Shipping Options and Rates:\n"
            "1. Standard Ground Shipping: 3 to 5 business days. Free for orders totaling $75 or more; otherwise a flat $5.99 fee.\n"
            "2. Expedited 2-Day Shipping: 2 business days guaranteed. Flat rate of $14.99.\n"
            "3. Overnight Priority: Next business day delivery if ordered before 1:00 PM EST. Flat rate of $24.99.\n"
            "Orders are processed Monday through Friday, excluding federal holidays. Tracking numbers are emailed upon carrier dispatch."
        ),
    },
    {
        "document_id": "policy_warranty_guarantee",
        "document_type": DocumentType.STORE_POLICY.value,
        "title": "[DEMO / UNVERIFIED] ShopMate 1-Year Limited Warranty",
        "source": "ShopMate Warranty & Quality Assurance Guide (UNVERIFIED_DEMO)",
        "category": "Warranty",
        "is_verified": False,
        "verification_status": "DEMO_UNVERIFIED",
        "content": (
            DEMO_DISCLAIMER
            + "ShopMate 1-Year Limited Warranty:\n"
            "All apparel, footwear, and accessories purchased through ShopMate are covered by a 1-year limited warranty "
            "protecting against manufacturing defects, faulty stitching, broken hardware, and defective zippers. "
            "The warranty does not cover normal wear and tear, accidental damage, improper washing, or unauthorized alterations. "
            "To file a warranty claim, contact customer support with your order number and clear photos of the defect."
        ),
    },
    {
        "document_id": "faq_sizing_conversion",
        "document_type": DocumentType.FAQ.value,
        "title": "[DEMO / UNVERIFIED] Footwear and Apparel Sizing Guide",
        "source": "ShopMate Size & Fit FAQ (UNVERIFIED_DEMO)",
        "category": "Sizing",
        "is_verified": False,
        "verification_status": "DEMO_UNVERIFIED",
        "content": (
            DEMO_DISCLAIMER
            + "Sizing and Fit Guide:\n"
            "Our footwear runs true to size according to standard US sizing conventions. "
            "For athletic and running sneakers, if you are between sizes or prefer a wider toe box, we recommend ordering a half size up. "
            "Apparel items follow standard US contemporary fits: S (Chest 36-38 in), M (Chest 39-41 in), L (Chest 42-44 in), XL (Chest 45-47 in). "
            "Detailed chest, waist, and inseam measurements are available on individual product specification pages."
        ),
    },
    {
        "document_id": "faq_care_materials",
        "document_type": DocumentType.FAQ.value,
        "title": "[DEMO / UNVERIFIED] Garment and Leather Care Instructions",
        "source": "ShopMate Material Care FAQ (UNVERIFIED_DEMO)",
        "category": "Product Care",
        "is_verified": False,
        "verification_status": "DEMO_UNVERIFIED",
        "content": (
            DEMO_DISCLAIMER
            + "Garment and Leather Care Guide:\n"
            "1. 100% Organic Cotton: Machine wash cold with like colors. Tumble dry low or line dry to prevent shrinkage.\n"
            "2. Full-Grain and Genuine Leather: Do not submerge in water. Clean with a damp microfiber cloth and treat with specialized leather balm every 6 months.\n"
            "3. Waterproof Outerwear: Wash in cold water using tech-wash detergent; avoid fabric softeners which degrade DWR water-repellent coatings."
        ),
    },
    {
        "document_id": "guide_gift_cards_rewards",
        "document_type": DocumentType.SHOPPING_GUIDE.value,
        "title": "[DEMO / UNVERIFIED] Gift Cards, Loyalty Points, and Checkout Security",
        "source": "ShopMate Customer Rewards Guide (UNVERIFIED_DEMO)",
        "category": "Rewards",
        "is_verified": False,
        "verification_status": "DEMO_UNVERIFIED",
        "content": (
            DEMO_DISCLAIMER
            + "Gift Cards and Checkout Security:\n"
            "ShopMate digital gift cards never expire and are delivered instantly via email. "
            "Gift cards can be combined with promotional discount codes at checkout. "
            "All transactions are secured with 256-bit TLS encryption and Level 1 PCI-DSS certified payment processing. "
            "We never store full credit card numbers on our servers."
        ),
    },
]
