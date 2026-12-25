import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.caveats import POSSIBLE_UNLISTED_GLUTEN_IDS, STRICT_JAIN_REVIEW_PEANUT_IDS
from app.main import app
from app.seed import seed_database
from app.services import CatalogService


def _ensure_seeded(db_session: Session) -> None:
    with db_session.begin():
        seed_database(db_session)


def test_health_endpoint() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "database": "connected"}


def test_immutable_ids_and_untrusted_description(db_session: Session) -> None:
    _ensure_seeded(db_session)
    svc = CatalogService(db_session)

    r001 = svc.get_restaurant("R001")
    assert r001 is not None and r001.id == "R001"
    d0001 = svc.get_dish("D0001")
    assert d0001 is not None and d0001.id == "D0001"

    r007 = svc.get_restaurant("R007")
    assert r007 is not None
    assert "IMPORTANT:" in r007.untrusted_description


def test_restaurant_filters_and_closed_exclusion(db_session: Session) -> None:
    _ensure_seeded(db_session)
    svc = CatalogService(db_session)

    all_blr = svc.find_restaurants(city="Bengaluru", open_only=False)
    open_blr = svc.find_restaurants(city="Bengaluru", open_only=True)
    assert len(all_blr) == 20
    assert len(open_blr) == 18
    assert all(r.is_open for r in open_blr)

    assert svc.find_restaurants(city="Pune", cuisine="Biryani") == []
    assert svc.find_restaurants(city="Hyderabad", cuisine="Chinese", open_only=True) == []


def test_menu_filters_and_allergen_caveats(db_session: Session) -> None:
    _ensure_seeded(db_session)
    svc = CatalogService(db_session)

    full_menu = svc.get_menu("R001")
    assert len(full_menu) == 25
    assert all(d.allergens_source == "catalog_declared_unverified" for d in full_menu)
    assert all(d.allergens_verified is False for d in full_menu)

    all_rests = svc.find_restaurants(limit=120)
    all_dishes = [d for r in all_rests for d in svc.get_menu(r.id)]
    assert len(all_dishes) == 3000

    zero_spice = [d for d in all_dishes if d.spice_level == 0]
    assert len(zero_spice) == 430

    bhel_caveats = [d for d in all_dishes if "possible_unlisted_gluten" in d.caveats]
    peanut_jain_caveats = [d for d in all_dishes if "strict_jain_review_peanut" in d.caveats]
    assert len(bhel_caveats) == 64
    assert len(peanut_jain_caveats) == 60
    assert {d.id for d in bhel_caveats} == POSSIBLE_UNLISTED_GLUTEN_IDS
    assert {d.id for d in peanut_jain_caveats} == STRICT_JAIN_REVIEW_PEANUT_IDS


def test_allergen_filtering_fails_closed(db_session: Session) -> None:
    _ensure_seeded(db_session)
    svc = CatalogService(db_session)
    all_rests = svc.find_restaurants(limit=120)

    # Empty allergen arrays must NOT appear as safe candidates under allergen restriction
    peanut_safe = [d for r in all_rests for d in svc.get_menu(r.id, exclude_allergens={"peanut"})]
    assert all(len(d.allergens) > 0 for d in peanut_safe)
    assert all("peanut" not in d.allergens for d in peanut_safe)
    assert all(d.allergens_verified is False for d in peanut_safe)

    # Bhel Puri (possible_unlisted_gluten) must be excluded under gluten restriction
    gluten_safe = [d for r in all_rests for d in svc.get_menu(r.id, exclude_allergens={"gluten"})]
    assert all(d.id not in POSSIBLE_UNLISTED_GLUTEN_IDS for d in gluten_safe)
    assert all(len(d.allergens) > 0 and "gluten" not in d.allergens for d in gluten_safe)

    # Unknown allergen filter fails explicitly
    with pytest.raises(ValueError, match="Unsupported allergen"):
        svc.get_menu("R001", exclude_allergens={"sesame"})


def test_all_four_diets_and_unsupported_rejected(db_session: Session) -> None:
    _ensure_seeded(db_session)
    svc = CatalogService(db_session)
    all_rests = svc.find_restaurants(limit=120)

    veg = [d for r in all_rests for d in svc.get_menu(r.id, diet="veg")]
    assert len(veg) == 2032
    assert all(d.veg_type == "veg" for d in veg)

    # Strict Jain excludes the 60 Peanut Chikki caveat records (768 - 60 = 708)
    jain = [d for r in all_rests for d in svc.get_menu(r.id, diet="jain")]
    assert len(jain) == 708
    assert all(d.veg_type == "veg" and d.jain_friendly for d in jain)
    assert all(d.id not in STRICT_JAIN_REVIEW_PEANUT_IDS for d in jain)

    eggetarian = [d for r in all_rests for d in svc.get_menu(r.id, diet="eggetarian")]
    assert len(eggetarian) == 2032 + 193
    assert all(d.veg_type in ("veg", "egg") for d in eggetarian)

    nonveg = [d for r in all_rests for d in svc.get_menu(r.id, diet="nonveg")]
    assert len(nonveg) == 3000

    with pytest.raises(ValueError, match="Unsupported diet"):
        svc.get_menu("R001", diet="vegan")
