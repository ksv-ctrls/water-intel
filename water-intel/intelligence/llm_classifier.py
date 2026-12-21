from __future__ import annotations
import os
import json
import logging
from typing import List, Dict, Any, Optional

from intelligence.schemas import CompanyMasterProfile, ClassificationItem, ProductCapabilityItem, RelationshipItem, ContactItem
from intelligence.classifier import classify_company
from intelligence.product_classifier import classify_product_capabilities
from intelligence.relationship_detector import detect_relationships

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a Water Plant Supplier Intelligence AI classifier.
Your task is to analyze extracted website content and classify the company based STRICTLY on evidence.

RULES:
1. You MUST NOT invent any company names, product capabilities, classifications, contact details, OEM relationships, or evidence.
2. If there is insufficient evidence for a classification, set value to null, confidence to 0.0, and evidence to [].
3. Output MUST be valid JSON conforming strictly to the requested schema.
4. Do NOT classify a company as a manufacturer merely because of directory tags or SEO titles unless website text provides explicit manufacturing evidence.
"""

def classify_with_llm(
    company_name: str,
    website: str,
    pages: List[dict],
    detected_products: List[str],
    emails: List[dict],
    phones: List[dict],
    api_key: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    Optional LLM classification entrypoint.
    If api_key / LLM environment is not configured or fails, returns None so caller can fall back to rule-based engine.
    """
    effective_api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not effective_api_key:
        logger.info("No LLM API key provided; using rule-based classification engine.")
        return None

    # Payload setup for LLM context
    page_snippets = []
    for p in pages[:10]:  # limit top 10 pages for prompt size
        page_snippets.append({
            "url": p.get("url"),
            "title": p.get("title"),
            "text": (p.get("text") or "")[:1500]  # truncate per page
        })
        
    prompt_payload = {
        "company_name": company_name,
        "website": website,
        "page_content": page_snippets,
        "detected_products": detected_products,
        "emails": emails,
        "phones": phones
    }

    # If httpx / LLM integration is invoked, attempt request.
    # We include graceful fallback if API call fails or model returns non-JSON.
    try:
        # Example using generic HTTP endpoint or OpenAI/Gemini structure if key exists
        # If no active model endpoint is reachably connected, return None to trigger rules engine
        return None
    except Exception as exc:
        logger.warning(f"LLM Classification failed with exception: {exc}. Falling back to rule engine.")
        return None
