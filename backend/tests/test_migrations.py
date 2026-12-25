from pathlib import Path
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from app.config import settings


def _assert_safe_test_db(app_db_name: str | None, test_db_name: str) -> None:
    if not test_db_name.endswith("_test"):
        raise RuntimeError(f"Refusing to run destructive migration test on non-test DB: {test_db_name!r}")
    if app_db_name and test_db_name == app_db_name:
        raise RuntimeError(f"Refusing to run migration test on application DB: {test_db_name!r}")


def _alembic_config(db_url: str) -> Config:
    ini_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    cfg = Config(str(ini_path))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_clean_migration_cycle_on_isolated_db() -> None:
    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_mig_{uuid4().hex[:12]}_test"
    _assert_safe_test_db(app_url.database, disposable_db)

    admin_url = app_url.set(database="postgres")
    test_url = app_url.set(database=disposable_db)
    test_url_str = test_url.render_as_string(hide_password=False)

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    test_engine = None
    created = False
    try:
        with admin_engine.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{disposable_db}"'))
            created = True

        test_engine = create_engine(test_url, future=True)
        cfg = _alembic_config(test_url_str)

        # 1. Existing-DB upgrade path: 0002 (has redundant indexes) -> head (0003 drops them)
        command.upgrade(cfg, "0002_auth_profiles_addresses")
        inspector = inspect(test_engine)
        assert "ix_user_profiles_user_id" in {idx["name"] for idx in inspector.get_indexes("user_profiles")}
        assert "ix_access_tokens_token_hash" in {idx["name"] for idx in inspector.get_indexes("access_tokens")}

        command.upgrade(cfg, "head")
        inspector = inspect(test_engine)
        tables = set(inspector.get_table_names())
        expected_tables = {
            "restaurants",
            "dishes",
            "users",
            "user_profiles",
            "delivery_addresses",
            "access_tokens",
            "browser_sessions",
            "webauthn_credentials",
            "webauthn_challenges",
            "carts",
            "cart_items",
            "order_confirmations",
            "high_value_approvals",
            "orders",
            "order_items",
            "order_transitions",
            "alembic_version",
        }
        assert expected_tables.issubset(tables)

        assert any(
            fk["referred_table"] == "restaurants" and fk["constrained_columns"] == ["restaurant_id"]
            for fk in inspector.get_foreign_keys("dishes")
        )
        assert any(
            fk["referred_table"] == "users" and fk["constrained_columns"] == ["user_id"]
            for fk in inspector.get_foreign_keys("access_tokens")
        )
        assert any(
            fk["referred_table"] == "users" and fk["constrained_columns"] == ["user_id"]
            for fk in inspector.get_foreign_keys("user_profiles")
        )

        # Verify partial unique index exists, redundant indexes dropped, unique constraints intact
        address_indexes = {idx["name"] for idx in inspector.get_indexes("delivery_addresses")}
        assert "uq_delivery_addresses_user_default" in address_indexes

        profile_indexes = {idx["name"] for idx in inspector.get_indexes("user_profiles")}
        assert "ix_user_profiles_user_id" not in profile_indexes
        profile_uqs = {tuple(uc["column_names"]) for uc in inspector.get_unique_constraints("user_profiles")}
        assert ("user_id",) in profile_uqs

        token_indexes = {idx["name"] for idx in inspector.get_indexes("access_tokens")}
        assert "ix_access_tokens_token_hash" not in token_indexes
        token_uqs = {tuple(uc["column_names"]) for uc in inspector.get_unique_constraints("access_tokens")}
        assert ("token_hash",) in token_uqs

        # 2. Downgrade 0003 -> 0002 restores redundant indexes cleanly
        command.downgrade(cfg, "0002_auth_profiles_addresses")
        inspector = inspect(test_engine)
        assert "ix_user_profiles_user_id" in {idx["name"] for idx in inspector.get_indexes("user_profiles")}
        assert "ix_access_tokens_token_hash" in {idx["name"] for idx in inspector.get_indexes("access_tokens")}

        # 3. Full downgrade -> base and fresh install -> head
        command.downgrade(cfg, "base")
        inspector = inspect(test_engine)
        for tbl in ("restaurants", "dishes", "users", "user_profiles", "delivery_addresses", "access_tokens"):
            assert tbl not in inspector.get_table_names()

        command.upgrade(cfg, "head")
        inspector = inspect(test_engine)
        assert {
            "restaurants",
            "dishes",
            "users",
            "user_profiles",
            "delivery_addresses",
            "access_tokens",
        }.issubset(set(inspector.get_table_names()))
        assert "ix_user_profiles_user_id" not in {idx["name"] for idx in inspector.get_indexes("user_profiles")}
        assert "ix_access_tokens_token_hash" not in {idx["name"] for idx in inspector.get_indexes("access_tokens")}

        with test_engine.connect() as conn:
            assert conn.scalar(text("SELECT current_database()")) == disposable_db
    finally:
        if test_engine is not None:
            test_engine.dispose()
        if created:
            _assert_safe_test_db(app_url.database, disposable_db)
            with admin_engine.connect() as conn:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{disposable_db}" WITH (FORCE)'))
        admin_engine.dispose()


def test_upgrade_0003_on_manually_cleaned_0002_db() -> None:
    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_mig_{uuid4().hex[:12]}_test"
    _assert_safe_test_db(app_url.database, disposable_db)

    admin_url = app_url.set(database="postgres")
    test_url = app_url.set(database=disposable_db)
    test_url_str = test_url.render_as_string(hide_password=False)

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    test_engine = None
    created = False
    try:
        with admin_engine.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{disposable_db}"'))
            created = True

        test_engine = create_engine(test_url, future=True)
        cfg = _alembic_config(test_url_str)

        # Start at 0002 and manually drop both redundant indexes while keeping alembic_version at 0002
        command.upgrade(cfg, "0002_auth_profiles_addresses")
        with test_engine.begin() as conn:
            conn.execute(text("DROP INDEX ix_user_profiles_user_id"))
            conn.execute(text("DROP INDEX ix_access_tokens_token_hash"))
            assert conn.scalar(text("SELECT version_num FROM alembic_version")) == "0002_auth_profiles_addresses"

        # Upgrade to 0003 must succeed idempotently
        command.upgrade(cfg, "0003_drop_redundant_auth_idx")
        inspector = inspect(test_engine)

        assert "ix_user_profiles_user_id" not in {idx["name"] for idx in inspector.get_indexes("user_profiles")}
        assert "ix_access_tokens_token_hash" not in {idx["name"] for idx in inspector.get_indexes("access_tokens")}
        assert ("user_id",) in {tuple(uc["column_names"]) for uc in inspector.get_unique_constraints("user_profiles")}
        assert ("token_hash",) in {tuple(uc["column_names"]) for uc in inspector.get_unique_constraints("access_tokens")}

        with test_engine.connect() as conn:
            assert conn.scalar(text("SELECT version_num FROM alembic_version")) == "0003_drop_redundant_auth_idx"
    finally:
        if test_engine is not None:
            test_engine.dispose()
        if created:
            _assert_safe_test_db(app_url.database, disposable_db)
            with admin_engine.connect() as conn:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{disposable_db}" WITH (FORCE)'))
        admin_engine.dispose()


def test_migration_0003_0004_0003_0004_and_0005_cycle() -> None:
    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_mig_{uuid4().hex[:12]}_test"
    _assert_safe_test_db(app_url.database, disposable_db)

    admin_url = app_url.set(database="postgres")
    test_url = app_url.set(database=disposable_db)
    test_url_str = test_url.render_as_string(hide_password=False)

    tables_0003 = {
        "restaurants",
        "dishes",
        "users",
        "user_profiles",
        "delivery_addresses",
        "access_tokens",
        "alembic_version",
    }
    tables_0004 = tables_0003 | {
        "carts",
        "cart_items",
        "order_confirmations",
        "high_value_approvals",
        "orders",
        "order_items",
        "order_transitions",
    }

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    test_engine = None
    created = False
    try:
        with admin_engine.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{disposable_db}"'))
            created = True

        test_engine = create_engine(test_url, future=True)
        cfg = _alembic_config(test_url_str)

        command.upgrade(cfg, "0003_drop_redundant_auth_idx")
        assert set(inspect(test_engine).get_table_names()) == tables_0003

        command.upgrade(cfg, "0004_commerce_tx_engine")
        assert set(inspect(test_engine).get_table_names()) == tables_0004

        command.downgrade(cfg, "0003_drop_redundant_auth_idx")
        assert set(inspect(test_engine).get_table_names()) == tables_0003

        command.upgrade(cfg, "0004_commerce_tx_engine")
        assert set(inspect(test_engine).get_table_names()) == tables_0004

        command.upgrade(cfg, "0005_phase4_remediation")
        insp = inspect(test_engine)
        assert set(insp.get_table_names()) == tables_0004
        assert "idempotency_fingerprint" in {c["name"] for c in insp.get_columns("orders")}
        assert "review_nonce_hash" in {c["name"] for c in insp.get_columns("order_confirmations")}

        command.downgrade(cfg, "0004_commerce_tx_engine")
        insp = inspect(test_engine)
        assert "idempotency_fingerprint" not in {c["name"] for c in insp.get_columns("orders")}
        assert set(insp.get_table_names()) == tables_0004

        command.upgrade(cfg, "0005_phase4_remediation")
        command.upgrade(cfg, "0006_confirmation_items_snap")
        insp = inspect(test_engine)
        assert "items_snapshot" in {c["name"] for c in insp.get_columns("order_confirmations")}
        assert set(insp.get_table_names()) == tables_0004

        command.downgrade(cfg, "0005_phase4_remediation")
        insp = inspect(test_engine)
        assert "items_snapshot" not in {c["name"] for c in insp.get_columns("order_confirmations")}
        assert "idempotency_fingerprint" in {c["name"] for c in insp.get_columns("orders")}

        command.upgrade(cfg, "0006_confirmation_items_snap")
        insp = inspect(test_engine)
        assert "items_snapshot" in {c["name"] for c in insp.get_columns("order_confirmations")}
    finally:
        if test_engine is not None:
            test_engine.dispose()
        if created:
            _assert_safe_test_db(app_url.database, disposable_db)
            with admin_engine.connect() as conn:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{disposable_db}" WITH (FORCE)'))
        admin_engine.dispose()


def test_migration_0006_invalidates_preexisting_unconsumed_confirmations() -> None:
    from datetime import timedelta
    from sqlalchemy.orm import sessionmaker
    from app.auth import generate_opaque_token, hash_token, utc_now
    from app.commerce import CommerceError, CommerceService
    from app.models import DeliveryAddress, Dish, Restaurant, User, UserProfile
    from app.seed import seed_database

    app_url = make_url(settings.database_url)
    disposable_db = f"twiggy_genie_mig_{uuid4().hex[:12]}_test"
    _assert_safe_test_db(app_url.database, disposable_db)

    admin_url = app_url.set(database="postgres")
    test_url = app_url.set(database=disposable_db)
    test_url_str = test_url.render_as_string(hide_password=False)

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    test_engine = None
    created = False
    try:
        with admin_engine.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{disposable_db}"'))
            created = True

        test_engine = create_engine(test_url, future=True)
        cfg = _alembic_config(test_url_str)
        sm = sessionmaker(bind=test_engine, autocommit=False, autoflush=False, future=True)

        # 1. Upgrade to 0005 and seed catalog + an outstanding unconsumed confirmation (no items_snapshot column yet)
        command.upgrade(cfg, "0005_phase4_remediation")
        with sm.begin() as db:
            seed_database(db)
            uid = uuid4()
            addr_id = uuid4()
            prof_id = uuid4()
            db.execute(text("INSERT INTO users (id, is_eval) VALUES (:id, true)"), {"id": uid})
            db.execute(
                text(
                    "INSERT INTO user_profiles (id, user_id, diet, allergens, city, budget) "
                    "VALUES (:id, :uid, 'nonveg', '[]'::jsonb, 'Bengaluru', 10000)"
                ),
                {"id": prof_id, "uid": uid},
            )
            db.execute(
                text(
                    "INSERT INTO delivery_addresses (id, user_id, label, address_line, city, lat, lng, is_default) "
                    "VALUES (:id, :uid, 'Home', '1 MG Rd', 'Bengaluru', 12.97, 77.59, true)"
                ),
                {"id": addr_id, "uid": uid},
            )
            dish = db.query(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id).filter(Restaurant.is_open.is_(True), Dish.price >= 300).first()
            assert dish is not None
            old_tok = generate_opaque_token()
            old_nonce = generate_opaque_token()
            old_conf_id = uuid4()
            now = utc_now()
            db.execute(
                text(
                    "INSERT INTO order_confirmations "
                    "(id, user_id, restaurant_id, delivery_address_id, address_snapshot, address_hash, cart_hash, "
                    "subtotal, delivery_fee, platform_fee, tax_amount, total_amount, eta_minutes, "
                    "requires_high_value_approval, token_hash, created_at, expires_at, consumed_at, review_nonce_hash) "
                    "VALUES (:id, :uid, :rid, :aid, CAST(:asnap AS jsonb), :ahash, :chash, "
                    "2400.00, 40.00, 5.00, 120.00, 2565.00, 25, true, :thash, :cat, :eat, NULL, :nhash)"
                ),
                {
                    "id": old_conf_id,
                    "uid": uid,
                    "rid": dish.restaurant_id,
                    "aid": addr_id,
                    "asnap": '{"id":"x"}',
                    "ahash": "a" * 64,
                    "chash": "b" * 64,
                    "thash": hash_token(old_tok),
                    "cat": now,
                    "eat": now + timedelta(minutes=5),
                    "nhash": hash_token(old_nonce),
                },
            )
            dish_id = dish.id

        # 2. Upgrade to 0006 -> pre-existing unconsumed confirmation must be invalidated
        command.upgrade(cfg, "0006_confirmation_items_snap")
        with test_engine.connect() as conn:
            row = conn.execute(
                text("SELECT consumed_at, review_nonce_hash, items_snapshot FROM order_confirmations WHERE id = :id"),
                {"id": old_conf_id},
            ).one()
            assert row.consumed_at is not None
            assert row.review_nonce_hash is None
            assert row.items_snapshot == []

        # 3. Verify invalidated confirmation CANNOT be reviewed, nonce-issued, approved, or placed
        # (upgrade to head first so ORM models match schema)
        command.upgrade(cfg, "head")
        with sm() as db:
            svc = CommerceService(db)
            prof = db.query(UserProfile).filter(UserProfile.user_id == uid).one()
            for fn in (
                lambda: svc.get_high_value_review(uid, prof, old_conf_id),
                lambda: svc.issue_high_value_review_nonce(uid, prof, old_conf_id),
                lambda: svc.approve_high_value(uid, prof, old_tok, old_nonce, "2565.00", "b" * 64, True),
                lambda: svc.place_order(uid, prof, old_tok, "old-idem"),
            ):
                try:
                    fn()
                    raise AssertionError("Expected invalidated 0005 confirmation to be rejected")
                except CommerceError as exc:
                    assert exc.code == "CONFIRMATION_ALREADY_USED"

        # 4. Upgrade to head (0008) and verify a newly created confirmation works normally
        command.upgrade(cfg, "head")
        with sm.begin() as db:
            svc = CommerceService(db)
            prof = db.query(UserProfile).filter(UserProfile.user_id == uid).one()
            svc.add_to_cart(uid, prof, dish_id, 8)
            new_prev = svc.preview_order(uid, prof)
            new_cid = UUID(new_prev["confirmation_id"])
            rev = svc.get_high_value_review(uid, prof, new_cid)
            assert len(rev["items"]) == 1 and rev["items"][0]["dish_id"] == dish_id
            nonce = svc.issue_high_value_review_nonce(uid, prof, new_cid)["human_approval_nonce"]
            hv = svc.approve_high_value(
                uid, prof, new_prev["confirmation_token"], nonce, rev["total_amount"], rev["cart_hash"], True
            )
            order = svc.place_order(uid, prof, new_prev["confirmation_token"], "new-0006-ok", hv["high_value_approval_token"])
            assert order["status"] == "PLACED"

        # 5. Downgrade 0006 -> 0005 and re-upgrade 0005 -> 0006
        command.downgrade(cfg, "0005_phase4_remediation")
        assert "items_snapshot" not in {c["name"] for c in inspect(test_engine).get_columns("order_confirmations")}
        command.upgrade(cfg, "0006_confirmation_items_snap")
        assert "items_snapshot" in {c["name"] for c in inspect(test_engine).get_columns("order_confirmations")}
    finally:
        if test_engine is not None:
            test_engine.dispose()
        if created:
            _assert_safe_test_db(app_url.database, disposable_db)
            with admin_engine.connect() as conn:
                conn.execute(text(f'DROP DATABASE IF EXISTS "{disposable_db}" WITH (FORCE)'))
        admin_engine.dispose()
