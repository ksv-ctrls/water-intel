from __future__ import annotations
import re
from urllib.parse import urlsplit, urlunsplit
import tldextract

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "gclid", "fbclid", "ref", "source", "s", "igshid"
}

GENERIC_EMAIL_PREFIXES = {
    "info": "generic_business",
    "contact": "generic_business",
    "office": "generic_business",
    "admin": "generic_business",
    "hello": "generic_business",
    "mail": "generic_business",
    "business": "generic_business",
    "general": "generic_business",
    "sales": "sales",
    "marketing": "sales",
    "biz": "sales",
    "commercial": "sales",
    "enquiry": "enquiry",
    "inquiry": "enquiry",
    "ask": "enquiry",
    "support": "support",
    "help": "support",
    "service": "support",
    "care": "support",
    "customercare": "support",
    "accounts": "accounts",
    "billing": "accounts",
    "finance": "accounts",
}

CORPORATE_SUFFIX_RE = re.compile(
    r"\b(pvt\.?\s*ltd\.?|private\s+limited|ltd\.?|limited|llp|inc\.?|corp\.?|corporation|co\.?|company|enterprises?|industries?)\b",
    re.IGNORECASE
)

def normalize_domain(url_or_domain: str) -> str:
    """
    Remove www, scheme, tracking parameters, fragments, trailing slashes.
    """
    if not url_or_domain:
        return ""
    text = url_or_domain.strip().lower()
    if not text.startswith(("http://", "https://")):
        text = "https://" + text
    parts = urlsplit(text)
    host = (parts.hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return host

def normalize_email(email: str) -> str:
    """
    Lowercase and trim whitespace.
    """
    if not email:
        return ""
    return email.strip().lower()

def classify_email(email: str) -> str:
    """
    Classify email into:
    generic_business, sales, enquiry, support, accounts, named_business_email, unknown
    """
    norm = normalize_email(email)
    if not norm or "@" not in norm:
        return "unknown"
    prefix = norm.split("@")[0].lower()
    
    if prefix in GENERIC_EMAIL_PREFIXES:
        return GENERIC_EMAIL_PREFIXES[prefix]
    
    # Check if prefix contains sub-words like info.chennai or sales-india
    prefix_clean = re.sub(r"[^a-z]", "", prefix)
    for key, sub_type in GENERIC_EMAIL_PREFIXES.items():
        if prefix.startswith(key) or key in prefix_clean:
            return sub_type
    
    # If prefix looks like a person's name (e.g., john.doe, saketh, ramesh_kumar)
    if re.match(r"^[a-z]+([\._\-][a-z]+)*$", prefix):
        return "named_business_email"
    
    return "unknown"

def normalize_phone(phone: str) -> str:
    """
    Normalize Indian phone numbers to +91XXXXXXXXXX or standard format.
    Strips non-digits except leading plus sign.
    """
    if not phone:
        return ""
    clean = re.sub(r"[^\d+]", "", phone.strip())
    digits_only = re.sub(r"\D", "", clean)
    
    # Indian 10-digit number handling
    if len(digits_only) == 10 and digits_only[0] in "6789":
        return f"+91{digits_only}"
    elif len(digits_only) == 11 and digits_only.startswith("0") and digits_only[1] in "6789":
        return f"+91{digits_only[1:]}"
    elif len(digits_only) == 12 and digits_only.startswith("91"):
        return f"+{digits_only}"
    elif len(digits_only) >= 10:
        # Landlines with area code e.g., 04424567890 -> +914424567890
        if digits_only.startswith("0"):
            return f"+91{digits_only[1:]}"
        elif not clean.startswith("+"):
            return f"+91{digits_only}"
        return f"+{digits_only}"
    
    return clean

def classify_phone(phone: str) -> str:
    """
    Classify phone number as mobile, landline, or unknown.
    """
    norm = normalize_phone(phone)
    digits = re.sub(r"\D", "", norm)
    if len(digits) == 12 and digits.startswith("91"):
        local = digits[2:]
        if len(local) == 10 and local[0] in "6789":
            return "mobile"
        return "landline"
    return "unknown"

def normalize_company_name(name: str) -> tuple[str, str]:
    """
    Returns (original_name, normalized_name).
    preserves original_name, normalizes corporate suffixes, punctuation, whitespace.
    """
    if not name:
        return ("", "")
    original_name = name.strip()
    
    # Clean corporate suffixes, punctuation
    cleaned = CORPORATE_SUFFIX_RE.sub(" ", original_name)
    cleaned = re.sub(r"[^\w\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    
    return (original_name, cleaned)
