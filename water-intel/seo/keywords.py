from __future__ import annotations
from typing import Dict, List, Optional

SEO_KEYWORD_TAXONOMY: Dict[str, Dict[str, str | List[str]]] = {
    "packaged_water": {
        "name": "Packaged Water Plant",
        "keywords": [
            "packaged drinking water plant manufacturer",
            "packaged drinking water plant supplier",
            "packaged water plant manufacturer",
            "packaged water plant supplier",
            "mineral water plant manufacturer",
            "mineral water plant supplier",
            "bottled water plant manufacturer",
            "bottled water plant supplier",
            "drinking water plant manufacturer",
            "drinking water plant supplier",
            "water bottling plant manufacturer",
            "water bottling plant supplier",
            "turnkey mineral water plant manufacturer",
            "automatic mineral water bottling plant"
        ]
    },
    "rfc": {
        "name": "RFC (Rinsing Filling Capping)",
        "keywords": [
            "automatic rinsing filling capping machine manufacturer",
            "rinsing filling capping machine manufacturer",
            "RFC machine manufacturer",
            "RFC machine supplier",
            "automatic RFC machine supplier",
            "water bottle rinsing filling capping machine",
            "rotary RFC machine manufacturer",
            "monoblock bottle filling machine supplier",
            "automatic bottle washing filling capping machine"
        ]
    },
    "bopp": {
        "name": "BOPP Labelling Machine",
        "keywords": [
            "BOPP labelling machine manufacturer",
            "BOPP labeling machine manufacturer",
            "BOPP labelling machine supplier",
            "automatic BOPP labelling machine",
            "water bottle labelling machine manufacturer",
            "water bottle labeling machine manufacturer",
            "hot melt BOPP labelling machine supplier",
            "wrap around BOPP labeling machine manufacturer"
        ]
    },
    "shrink_wrapping": {
        "name": "Shrink Wrapping Machine",
        "keywords": [
            "automatic shrink wrapping machine manufacturer",
            "shrink wrapping machine manufacturer",
            "automatic shrink wrapper machine manufacturer",
            "water bottle shrink wrapping machine",
            "automatic shrink wrapper supplier",
            "group shrink wrapping machine supplier",
            "pack shrink wrapper for bottle plant"
        ]
    },
    "jar": {
        "name": "20L Jar Filling Machine",
        "keywords": [
            "20 litre jar filling machine manufacturer",
            "20L jar filling machine manufacturer",
            "20 litre jar filling machine supplier",
            "jar washing filling capping machine",
            "20 litre water jar plant",
            "20L water jar filling machine",
            "automatic 20L jar washing filling capping machine",
            "20 litre bottled water jar plant manufacturer"
        ]
    }
}

SEO_CATEGORY_ALIASES = {
    "shrink_wrapper": "shrink_wrapping",
}

def get_keywords_for_category(category: Optional[str] = None) -> List[str]:
    """
    Returns keywords for a given category code or all categories if category is None.
    """
    if category:
        cat_key = category.lower()
        cat_key = SEO_CATEGORY_ALIASES.get(cat_key, cat_key)
        cat_data = SEO_KEYWORD_TAXONOMY.get(cat_key)
        if not cat_data:
            raise ValueError(f"Unknown category code '{category}'. Supported: {list(SEO_KEYWORD_TAXONOMY.keys())}")
        return list(cat_data["keywords"])
    
    all_kws = []
    for info in SEO_KEYWORD_TAXONOMY.values():
        all_kws.extend(info["keywords"])
    return sorted(set(all_kws))
