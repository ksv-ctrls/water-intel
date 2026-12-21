import pytest
from intelligence.normalization import (
    normalize_domain, normalize_email, classify_email,
    normalize_phone, classify_phone, normalize_company_name
)

def test_company_name_normalization():
    orig, norm = normalize_company_name("Apex Water Technologies Pvt. Ltd.")
    assert orig == "Apex Water Technologies Pvt. Ltd."
    assert norm == "apex water technologies"

    orig2, norm2 = normalize_company_name("Madurai Pure Bottling Systems Private Limited")
    assert norm2 == "madurai pure bottling systems"

    orig3, norm3 = normalize_company_name("HydroTech Solutions LLP")
    assert norm3 == "hydrotech solutions"


def test_domain_matching_and_normalization():
    assert normalize_domain("https://www.apexwater.com/products?utm_source=google#about") == "apexwater.com"
    assert normalize_domain("http://sub.apexwater.co.in/") == "sub.apexwater.co.in"
    assert normalize_domain("apexwater.com") == "apexwater.com"


def test_email_normalization_and_classification():
    assert normalize_email("  INFO@ApexWater.COM  ") == "info@apexwater.com"
    assert classify_email("info@apexwater.com") == "generic_business"
    assert classify_email("sales@apexwater.com") == "sales"
    assert classify_email("enquiry@apexwater.com") == "enquiry"
    assert classify_email("support@apexwater.com") == "support"
    assert classify_email("accounts@apexwater.com") == "accounts"
    assert classify_email("saketh.royal@apexwater.com") == "named_business_email"


def test_phone_normalization_and_classification():
    # Indian 10-digit mobile
    assert normalize_phone("9876543210") == "+919876543210"
    assert classify_phone("9876543210") == "mobile"

    # Indian landline with 044 area code
    assert normalize_phone("044-24567890") == "+914424567890"
    assert classify_phone("044-24567890") == "landline"

    # +91 formatted string
    assert normalize_phone("+91 98765 43210") == "+919876543210"
    assert classify_phone("+91 98765 43210") == "mobile"
