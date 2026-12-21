from __future__ import annotations
from typing import List, Optional
from seo.keywords import SEO_KEYWORD_TAXONOMY, get_keywords_for_category
from seo.locations import SEO_LOCATIONS, get_location_info
from seo.schemas import SEOSearchQuery

def generate_seo_queries(
    category: Optional[str] = None,
    city: Optional[str] = None,
    keyword: Optional[str] = None,
    location: Optional[str] = None,
    search_engine: str = "google"
) -> List[SEOSearchQuery]:
    """
    Generate controlled combinations of category, keyword, and location.
    Prevents uncontrolled combinatorial explosion and duplicate query strings.
    """
    if category:
        categories_to_process = [category.strip().lower()]
        if categories_to_process[0] not in SEO_KEYWORD_TAXONOMY:
            raise ValueError(f"Unknown category code '{category}'.")
    elif keyword:
        categories_to_process = ["custom"]
    else:
        categories_to_process = list(SEO_KEYWORD_TAXONOMY.keys())
    
    # Determine target locations
    loc_input = city or location
    target_locations = []
    if loc_input:
        info = get_location_info(loc_input)
        target_locations = [info.name if info else loc_input.strip()]
    else:
        # Default target set: Tamil Nadu state plus top industrial hubs
        target_locations = ["Tamil Nadu", "Chennai", "Coimbatore", "Sriperumbudur", "Ambattur"]
        
    queries: List[SEOSearchQuery] = []
    seen_query_texts = set()
    
    for cat in categories_to_process:
        if keyword:
            kw_list = [keyword.strip()]
        else:
            kw_list = get_keywords_for_category(cat)
            
        for kw in kw_list:
            for loc in target_locations:
                query_text = f"{kw} {loc}".strip()
                if query_text.lower() not in seen_query_texts:
                    seen_query_texts.add(query_text.lower())
                    queries.append(SEOSearchQuery(
                        category=cat,
                        keyword=kw,
                        location=loc,
                        query_text=query_text,
                        search_engine=search_engine
                    ))
                    
    return queries
