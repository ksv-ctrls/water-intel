from itertools import product
from discovery.taxonomy import CATEGORIES, CATEGORY_ALIASES


INTENTS = [
    "manufacturer",
    "manufacturer supplier",
    "OEM",
    "supplier",
    "dealer",
    "company",
    "turnkey provider",
]

SOURCE_DOMAINS = {
    "indiamart": "site:indiamart.com",
    "tradeindia": "site:tradeindia.com",
    "aajjo": "site:aajjo.com",
    "exportersindia": "site:exportersindia.com",
    "justdial": "site:justdial.com",
}


def generate_queries(category: str, city: str | None = None, state: str = "Tamil Nadu"):
    cat_key = category.lower() if category else ""
    cat_key = CATEGORY_ALIASES.get(cat_key, cat_key)
    if cat_key not in CATEGORIES:
        raise ValueError(
            f"Unknown category '{category}'. "
            f"Choose from: {', '.join(CATEGORIES)}"
        )

    terms = CATEGORIES[cat_key]["terms"]
    locations = [city] if city else [state]

    rows = []

    for term, location, intent in product(terms, locations, INTENTS):
        rows.append({
            "category": category,
            "term": term,
            "location": location,
            "intent": intent,
            "source": "web",
            "query": f'"{term}" {location} {intent}',
        })

    # Directory-specific discovery queries.
    for term, location in product(terms, locations):
        for source, domain_filter in SOURCE_DOMAINS.items():
            rows.append({
                "category": category,
                "term": term,
                "location": location,
                "intent": "directory",
                "source": source,
                "query": f'{domain_filter} "{term}" {location}',
            })

    return rows
