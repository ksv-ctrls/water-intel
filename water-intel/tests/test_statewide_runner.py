"""
Tests for Master Tamil Nadu Statewide Discovery Runner, District Mapping, and Checkpoint Manager.
"""
import pytest
from pathlib import Path
from discovery.tamil_nadu_districts import (
    TAMIL_NADU_DISTRICTS,
    get_all_districts,
    get_localities_for_district,
    get_all_localities,
)
from discovery.checkpoint import (
    DiscoveryCheckpointManager,
    make_unit_key,
)
from discovery.batch_runner import (
    CATEGORIES,
    build_search_plan,
    run_statewide_discovery,
)


def test_tamil_nadu_38_districts():
    """Verify all 38 official districts exist."""
    districts = get_all_districts()
    assert len(districts) == 38
    assert len(TAMIL_NADU_DISTRICTS) == 38

    expected = [
        "Ariyalur", "Chengalpattu", "Chennai", "Coimbatore", "Cuddalore",
        "Dharmapuri", "Dindigul", "Erode", "Kallakurichi", "Kancheepuram",
        "Karur", "Krishnagiri", "Madurai", "Mayiladuthurai", "Nagapattinam",
        "Kanniyakumari", "Namakkal", "Perambalur", "Pudukkottai", "Ramanathapuram",
        "Ranipet", "Salem", "Sivaganga", "Tenkasi", "Thanjavur",
        "Theni", "Thoothukudi", "Tiruchirappalli", "Tirunelveli", "Tirupathur",
        "Tiruppur", "Tiruvallur", "Tiruvarur", "Tiruvannamalai", "The Nilgiris",
        "Vellore", "Viluppuram", "Virudhunagar",
    ]
    for d in expected:
        assert d in districts, f"Missing district: {d}"
        d_info = TAMIL_NADU_DISTRICTS[d]
        assert len(d_info.localities) >= 1
        assert any(loc.priority == 1 for loc in d_info.localities)


def test_checkpoint_manager(tmp_path: Path):
    """Test persistent checkpoint manager behavior."""
    cp_file = tmp_path / "test_cp.json"
    mgr = DiscoveryCheckpointManager(filepath=cp_file)

    key = make_unit_key("Chennai", "Ambattur", "rfc", "RFC machine manufacturer", "google_places")
    assert not mgr.is_completed(key)
    assert mgr.completed_count == 0

    mgr.mark_completed(
        district="Chennai",
        locality="Ambattur",
        category="rfc",
        query="RFC machine manufacturer",
        provider="google_places",
        candidates_count=5,
        new_companies_count=2,
    )

    assert mgr.is_completed(key)
    assert mgr.completed_count == 1
    assert key in mgr.get_completed_keys()

    # Re-instantiate to verify persistence
    mgr2 = DiscoveryCheckpointManager(filepath=cp_file)
    assert mgr2.is_completed(key)
    assert mgr2.completed_count == 1


def test_build_search_plan_within_quota():
    """Verify that build_search_plan generates valid units strictly within the 3000 quota limit."""
    plan = build_search_plan()
    assert len(plan) > 500
    assert len(plan) <= 3000, f"Plan length {len(plan)} exceeds safety limit of 3000!"

    # Verify priority sorting
    priorities = [u.priority for u in plan]
    assert priorities == sorted(priorities), "Search units are not sorted by priority tier!"

    # Verify all 5 categories are represented
    categories_in_plan = {u.category for u in plan}
    for cat in CATEGORIES:
        assert cat in categories_in_plan

    # Verify all 38 districts are represented
    districts_in_plan = {u.district for u in plan}
    assert len(districts_in_plan) == 38


def test_build_search_plan_filters():
    """Verify category and district filtering."""
    rfc_plan = build_search_plan(category_filter="rfc")
    assert all(u.category == "rfc" for u in rfc_plan)

    salem_plan = build_search_plan(district_filter="Salem")
    assert all(u.district == "Salem" for u in salem_plan)


def test_statewide_discovery_dry_run(monkeypatch):
    """Verify that dry-run returns stats without making external requests."""
    # Ensure Google Places API is NOT called
    stats = run_statewide_discovery(dry_run=True, category="rfc", district="Salem")
    assert stats.google_places_requests == 0
    assert stats.total_planned_units > 0
    assert not stats.quota_exhausted
