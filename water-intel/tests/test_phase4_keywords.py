import pytest
from seo.keywords import (
    SEO_KEYWORD_TAXONOMY,
    get_keywords_for_category,
)


def test_all_five_categories_defined():
    expected = {"packaged_water", "rfc", "bopp", "shrink_wrapping", "jar"}
    assert expected == set(SEO_KEYWORD_TAXONOMY.keys())


def test_packaged_water_keywords_non_empty():
    kws = get_keywords_for_category("packaged_water")
    assert len(kws) >= 5
    assert any("mineral water plant" in k.lower() for k in kws)


def test_rfc_keywords_non_empty():
    kws = get_keywords_for_category("rfc")
    assert len(kws) >= 3
    assert any("rfc" in k.lower() for k in kws)


def test_bopp_keywords_non_empty():
    kws = get_keywords_for_category("bopp")
    assert len(kws) >= 3
    assert any("bopp" in k.lower() for k in kws)


def test_shrink_wrapping_keywords_non_empty():
    kws = get_keywords_for_category("shrink_wrapping")
    assert len(kws) >= 3
    assert any("shrink" in k.lower() for k in kws)
    assert "automatic shrink wrapping machine manufacturer" in kws
    assert "shrink wrapping machine manufacturer" in kws
    assert "automatic shrink wrapper machine manufacturer" in kws


def test_shrink_wrapper_alias_supported():
    kws_wrapping = get_keywords_for_category("shrink_wrapping")
    kws_wrapper = get_keywords_for_category("shrink_wrapper")
    assert kws_wrapping == kws_wrapper


def test_jar_keywords_non_empty():
    kws = get_keywords_for_category("jar")
    assert len(kws) >= 3
    assert any("jar" in k.lower() for k in kws)


def test_get_all_keywords():
    all_kws = get_keywords_for_category(None)
    assert len(all_kws) >= 20
    # No duplicates (get_keywords_for_category returns sorted set)
    assert len(all_kws) == len(set(all_kws))


def test_unknown_category_raises():
    with pytest.raises(ValueError, match="Unknown category code"):
        get_keywords_for_category("nonexistent_category")
