"""Customer CRM foundation tests (QR capture, discounts, gating, tenancy)."""

from __future__ import annotations

import csv
import io
import json
import os
import sys
from datetime import date, datetime, timezone

import pytest

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT = os.path.abspath(os.path.join(SCRIPTS, ".."))
APP_DIR = os.path.join(ROOT, "3_App")
sys.path.insert(0, SCRIPTS)

import crm as CRM  # noqa: E402
from sqlite_store import SqliteStore  # noqa: E402


def _store(tmp_path, name="store.db"):
    return SqliteStore(
        str(tmp_path / name),
        restaurant_id="rest_001",
        restaurant_name="Fraiche",
        restaurant_slug="fraiche",
    )


def _add(store, name="Ada Obi", phone="0801 234 5678", email="ada@example.com",
         birthday="1995-12-31", consent=True):
    return store.register_customer(
        name=name,
        phone=phone,
        email=email,
        birthday=birthday,
        consent=consent,
        today=date(2026, 12, 31),
    )


# ---- Plan gating ---------------------------------------------------------

def test_crm_plan_tiers_and_aliases():
    assert CRM.plan_tier("Starter") == "starter"
    assert CRM.plan_tier("Basic") == "starter"
    assert CRM.plan_tier("Growth") == "growth"
    assert CRM.plan_tier("Pro") == "growth"
    assert CRM.plan_tier("Enterprise") == "enterprise"
    assert CRM.plan_tier("Executive") == "enterprise"
    assert CRM.plan_tier(None) == "starter"
    assert CRM.plan_tier("unknown") == "starter"

    for feature in ("qr_signup", "discount_codes", "customer_list",
                    "customer_search", "manual_redeem"):
        assert CRM.feature_enabled("Starter", feature)
        assert CRM.feature_enabled("Growth", feature)
        assert CRM.feature_enabled("Enterprise", feature)

    for feature in ("birthdays", "segments", "message_templates",
                    "csv_export", "notes_tags"):
        assert not CRM.feature_enabled("Starter", feature)
        assert CRM.feature_enabled("Growth", feature)
        assert CRM.feature_enabled("Pro", feature)
        assert CRM.feature_enabled("Enterprise", feature)

    for feature in ("automation", "multi_outlet", "team_roles",
                    "pos_linkage", "advanced_rules"):
        assert not CRM.feature_enabled("Growth", feature)
        assert CRM.feature_enabled("Enterprise", feature)
        assert CRM.feature_enabled("Executive", feature)


# ---- Normalisation and validation ---------------------------------------

def test_crm_normalisation_and_validation():
    assert CRM.normalize_phone("0801 234 5678") == "+2348012345678"
    assert CRM.normalize_phone("+234 801 234 5678") == "+2348012345678"
    assert CRM.normalize_phone("2348012345678") == "+2348012345678"
    assert CRM.normalize_phone("8012345678") == "+2348012345678"
    assert CRM.normalize_phone("+44 20 7946 0958") == "+442079460958"

    for bad_phone in ("", "abc", "12345", "08012"):
        with pytest.raises(CRM.CrmValidationError):
            CRM.normalize_phone(bad_phone)

    assert CRM.normalize_email(" Ada@Example.COM ") == "ada@example.com"
    with pytest.raises(CRM.CrmValidationError):
        CRM.normalize_email("not-an-email")
    assert CRM.normalize_name("  Ada   Obi ") == "Ada Obi"
    with pytest.raises(CRM.CrmValidationError):
        CRM.normalize_name("A")

    assert CRM.parse_birthday("1995-12-31", today=date(2026, 12, 31)) == "1995-12-31"
    assert CRM.parse_birthday("31/12/1995", today=date(2026, 12, 31)) == "1995-12-31"
    assert CRM.parse_birthday("", today=date(2026, 12, 31)) is None
    with pytest.raises(CRM.CrmValidationError):
        CRM.parse_birthday("2030-01-01", today=date(2026, 12, 31))
    with pytest.raises(CRM.CrmValidationError):
        CRM.parse_birthday("not-a-date", today=date(2026, 12, 31))

    offer = CRM.validate_offer(30, None)
    assert offer == {"percent": 30.0, "label": "30% off your next meal"}
    for bad_percent in (0, -5, 101, "abc"):
        with pytest.raises(CRM.CrmValidationError):
            CRM.validate_offer(bad_percent, "offer")


# ---- Capture, duplicates, discounts, history ----------------------------

def test_crm_register_issues_one_time_code_and_persists_restart(tmp_path):
    db = str(tmp_path / "restart.db")
    store = SqliteStore(db, restaurant_id="rest_001", restaurant_name="Fraiche",
                        restaurant_slug="fraiche")
    result = _add(store)
    assert result["created"] is True
    assert result["updated"] is False
    customer = result["customer"]
    discount = result["discount"]
    assert customer["name"] == "Ada Obi"
    assert customer["phone"] == "+2348012345678"
    assert customer["email"] == "ada@example.com"
    assert customer["birthday"] == "1995-12-31"
    assert customer["consent"] is True
    assert discount["status"] == "issued"
    assert discount["discount_percent"] == 30.0
    assert discount["offer_label"] == "30% off your next meal"
    assert discount["code"].startswith("FRA-")
    assert customer["discount_code"] == discount["code"]
    assert customer["discount_status"] == "issued"

    # A second store instance sees the same customer, code and audit trail.
    reopened = SqliteStore(db, restaurant_id="rest_001", restaurant_name="Fraiche",
                           restaurant_slug="fraiche")
    rows = reopened.list_customers()
    assert len(rows) == 1
    assert rows[0]["discount_code"] == discount["code"]
    assert reopened.get_customer(customer["id"])["email"] == "ada@example.com"
    assert [row["action"] for row in reopened.customer_history()] == [
        "create", "discount_issued",
    ]


def test_crm_duplicate_is_explicit_and_update_keeps_original_code(tmp_path):
    store = _store(tmp_path)
    first = _add(store)
    with pytest.raises(CRM.DuplicateCustomerError) as info:
        _add(store, name="Another Name", phone="+234 801 234 5678",
             email="other@example.com")
    assert info.value.existing["id"] == first["customer"]["id"]
    assert len(store.list_customers()) == 1
    assert len(store.list_discount_codes()) == 1

    updated = store.register_customer(
        name="Ada N. Obi",
        phone="08012345678",
        email="ada.new@example.com",
        birthday="1994-12-31",
        consent=True,
        duplicate_action="update",
        today=date(2026, 12, 31),
    )
    assert updated["created"] is False
    assert updated["updated"] is True
    assert updated["customer"]["id"] == first["customer"]["id"]
    assert updated["customer"]["name"] == "Ada N. Obi"
    assert updated["customer"]["email"] == "ada.new@example.com"
    assert updated["customer"]["birthday"] == "1994-12-31"
    assert updated["discount"]["code"] == first["discount"]["code"]
    assert len(store.list_customers()) == 1
    assert len(store.list_discount_codes()) == 1

    same = store.register_customer(
        name="Ada N. Obi",
        phone="08012345678",
        email="ada.new@example.com",
        birthday="1994-12-31",
        consent=True,
        duplicate_action="update",
        today=date(2026, 12, 31),
    )
    assert same["updated"] is False
    history = [row["action"] for row in store.customer_history()]
    assert history.count("update") == 1
    assert history.count("create") == 1
    assert history.count("discount_issued") == 1


def test_crm_consent_required_and_export_excludes_withdrawn(tmp_path):
    store = _store(tmp_path)
    with pytest.raises(CRM.CrmValidationError):
        _add(store, consent=False)
    assert store.list_customers() == []

    one = _add(store)
    two = _add(store, name="Bola Ade", phone="0809 876 5432", email="bola@example.com")
    store.set_customer_consent(two["customer"]["id"], False)
    assert len(store.list_customers()) == 2
    assert len(store.list_customers(consent_only=True)) == 1
    assert [row["name"] for row in store.list_customers(consent_only=True)] == ["Ada Obi"]

    exported = CRM.export_customers_csv(
        store.list_customers(), restaurant_slug="fraiche"
    )
    assert exported["exported"] == 1
    assert exported["excluded"] == 1
    assert exported["filename"] == "sandwich_fraiche_customers.csv"
    parsed = list(csv.DictReader(io.StringIO(exported["bytes"].decode("utf-8-sig"))))
    assert len(parsed) == 1
    assert parsed[0]["name"] == "Ada Obi"
    assert parsed[0]["consent"] == "yes"
    assert "Bola Ade" not in exported["bytes"].decode("utf-8-sig")
    assert any(row["action"] == "consent" for row in store.customer_history())
    # Re-consenting makes the second customer exportable.
    store.set_customer_consent(two["customer"]["id"], True)
    assert CRM.export_customers_csv(store.list_customers())["exported"] == 2


def test_crm_discount_offer_is_configurable_and_redeems_once(tmp_path):
    store = _store(tmp_path)
    saving_offer = store.set_discount_offer(20, "20% off lunch")
    assert saving_offer == {"percent": 20.0, "label": "20% off lunch"}
    first = _add(store)
    code = first["discount"]["code"]
    assert first["discount"]["discount_percent"] == 20.0
    assert first["discount"]["offer_label"] == "20% off lunch"

    # Changing the offer does not rewrite an already-issued code.
    store.set_discount_offer(35, "35% off dinner")
    assert store.get_discount_offer() == {"percent": 35.0, "label": "35% off dinner"}
    assert store.list_discount_codes()[0]["offer_label"] == "20% off lunch"

    redeemed = store.redeem_discount(code.lower(), redeemed_by="Frainche")
    assert redeemed["status"] == "redeemed"
    assert redeemed["redeemed_by"] == "Frainche"
    assert redeemed["redeemed_at"]
    assert store.get_customer(first["customer"]["id"])["discount_status"] == "redeemed"
    with pytest.raises(CRM.DiscountStateError):
        store.redeem_discount(code, redeemed_by="Frainche")
    with pytest.raises(CRM.DiscountNotFoundError):
        store.redeem_discount("FRA-NOPE00")
    assert store.customer_history()[-1]["action"] == "discount_redeemed"


def test_crm_notes_tags_search_and_history(tmp_path):
    store = _store(tmp_path)
    customer = _add(store)["customer"]
    updated = store.update_customer_notes_tags(
        customer["id"], notes="Loves jollof", tags=["VIP", "Birthday", "vip"]
    )
    assert updated["notes"] == "Loves jollof"
    assert updated["tags"] == ["VIP", "Birthday"]
    assert len(store.list_customers(search="jollof")) == 1
    assert len(store.list_customers(search="ada@example")) == 1
    assert len(store.list_customers(tag="vip")) == 1
    assert store.list_customers(tag="other") == []
    assert any(row["action"] == "notes_tags" for row in store.customer_history())

    with pytest.raises(CRM.CustomerNotFoundError):
        store.update_customer_notes_tags(9999, notes="x")
    other = _store(tmp_path, "other.db")
    with pytest.raises(CRM.CustomerNotFoundError):
        other.update_customer_notes_tags(customer["id"], notes="x")


# ---- Tenancy and schema --------------------------------------------------

def test_crm_tenant_isolation_by_restaurant_id(tmp_path):
    db = str(tmp_path / "multi.db")
    tenant_a = SqliteStore(db, "rest_a", "Restaurant A", "rest-a")
    tenant_b = SqliteStore(db, "rest_b", "Restaurant B", "rest-b")
    a = tenant_a.register_customer(
        name="A Customer", phone="0801 111 1111", email="a@example.com",
        birthday=None, consent=True,
    )
    b = tenant_b.register_customer(
        name="B Customer", phone="0801 111 1111", email="b@example.com",
        birthday=None, consent=True,
    )
    assert a["customer"]["restaurant_id"] == "rest_a"
    assert b["customer"]["restaurant_id"] == "rest_b"
    assert a["customer"]["id"] != b["customer"]["id"]
    assert [row["name"] for row in tenant_a.list_customers()] == ["A Customer"]
    assert [row["name"] for row in tenant_b.list_customers()] == ["B Customer"]
    assert tenant_a.get_customer(b["customer"]["id"]) is None
    assert tenant_b.get_customer(a["customer"]["id"]) is None

    # A code from tenant A cannot be redeemed or seen by tenant B.
    with pytest.raises(CRM.DiscountNotFoundError):
        tenant_b.redeem_discount(a["discount"]["code"])
    assert tenant_b.list_discount_codes()[0]["status"] == "issued"
    tenant_a.redeem_discount(a["discount"]["code"])
    assert tenant_b.list_discount_codes()[0]["status"] == "issued"
    assert tenant_a.customer_history(b["customer"]["id"]) == []
    assert tenant_a.get_restaurant_by_slug("rest-b")["id"] == "rest_b"
    assert tenant_a.get_restaurant_by_slug("missing") is None

    # All CRM tables carry restaurant_id and are separate rows per tenant.
    import sqlite3
    conn = sqlite3.connect(db)
    try:
        for table in ("customers", "discount_codes", "customer_history"):
            columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
            assert "restaurant_id" in columns, table
        rows = conn.execute("SELECT DISTINCT restaurant_id FROM customers").fetchall()
        assert {row[0] for row in rows} == {"rest_a", "rest_b"}
    finally:
        conn.close()


# ---- Birthdays, segments, templates, CSV, QR ----------------------------

def test_crm_birthdays_and_segments():
    today = date(2026, 12, 31)
    assert CRM.next_birthday("2000-02-29", today=date(2026, 2, 28)) == date(2026, 2, 28)
    assert CRM.next_birthday("2000-02-29", today=date(2026, 3, 1)) == date(2027, 2, 28)

    customers = [
        {"id": 1, "name": "Bola", "birthday": "1990-12-31", "consent": True,
         "tags": ["VIP"], "created_at": "2026-12-20T10:00:00+00:00"},
        {"id": 2, "name": "Ada", "birthday": "1995-01-02", "consent": True,
         "tags": [], "created_at": "2026-01-01T10:00:00+00:00"},
        {"id": 3, "name": "Chidi", "birthday": "2000-03-15", "consent": False,
         "tags": ["vip"], "created_at": "2026-12-31T10:00:00+00:00"},
        {"id": 4, "name": "Damilola", "birthday": None, "consent": True,
         "tags": [], "created_at": "2026-11-01T10:00:00+00:00"},
    ]
    upcoming = CRM.upcoming_birthdays(customers, today=today, days=30)
    assert [row["name"] for row in upcoming] == ["Bola", "Ada"]
    assert [row["days_until"] for row in upcoming] == [0, 2]
    assert [row["name"] for row in CRM.birthday_this_month(customers, today=today)] == ["Bola"]

    assert [row["name"] for row in CRM.segment_customers(customers, "birthday_month", today=today)] == ["Bola"]
    assert [row["name"] for row in CRM.segment_customers(customers, "birthday_upcoming", today=today)] == ["Bola", "Ada"]
    assert {row["name"] for row in CRM.segment_customers(customers, "new_30d", today=today)} == {"Bola", "Chidi"}
    assert {row["name"] for row in CRM.segment_customers(customers, "consented", today=today)} == {"Bola", "Ada", "Damilola"}
    assert [row["name"] for row in CRM.segment_customers(customers, "missing_birthday", today=today)] == ["Damilola"]
    assert {row["name"] for row in CRM.segment_customers(customers, "tag:vip", today=today)} == {"Bola", "Chidi"}
    options = CRM.segment_options(customers)
    assert ("tag:vip", "Tag · VIP") in options


def test_crm_message_templates_and_qr():
    message = CRM.render_message(
        "welcome", restaurant_name="Fraiche", customer_name="Ada",
        offer_label="30% off your next meal", discount_code="FRA-ABC123",
    )
    assert "Ada" in message and "Fraiche" in message
    assert "30% off your next meal" in message
    assert "FRA-ABC123" in message
    no_code = CRM.render_message(
        "birthday", restaurant_name="Fraiche", customer_name="Ada",
        offer_label="30% off your next meal", discount_code="",
    )
    assert "Happy birthday" in no_code and "Your code" not in no_code
    with pytest.raises(CRM.CrmValidationError):
        CRM.render_message("missing", restaurant_name="Fraiche")

    url = CRM.join_url("https://sandwich-io.streamlit.app/", "Fraiche")
    assert url == "https://sandwich-io.streamlit.app/?join=fraiche"
    assert CRM.slugify("Fraiche Restaurant!") == "fraiche-restaurant"
    svg = CRM.build_qr_svg(url)
    assert "<svg" in svg and "</svg>" in svg


# ---- UI checks -----------------------------------------------------------

def test_crm_ui_public_qr_join_without_login_and_explicit_duplicate(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    db = str(tmp_path / "join_ui.db")
    monkeypatch.setenv("SANDWICH_DB", db)
    app = os.path.join(APP_DIR, "app.py")
    at = AppTest.from_file(app, default_timeout=120)
    at.query_params["join"] = "fraiche"
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    labels = [b.label for b in at.button]
    assert "Home" not in labels and "Sign in" not in labels
    markdown = "\n".join(m.value for m in at.markdown)
    assert "Fraiche" in markdown and "30% off your next meal" in markdown

    at.text_input(key="join_name").set_value("Ada Obi")
    at.text_input(key="join_phone").set_value("0801 234 5678")
    at.text_input(key="join_email").set_value("ada@example.com")
    at.text_input(key="join_birthday").set_value("1995-12-31")
    at.checkbox(key="join_consent").check()
    for button in at.get("form_submit_button"):
        if button.label == "Join & get my discount":
            button.click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    store = SqliteStore(db, "rest_001", "Fraiche", "fraiche")
    code = store.list_discount_codes()[0]["code"]
    result_html = "\n".join(m.value for m in at.markdown if "join-result" in m.value)
    assert code in result_html
    assert "Welcome, Ada Obi" in result_html

    # Same phone again: no silent overwrite until the explicit update button.
    at.button(key="join_reset").click()
    at.run()
    at.text_input(key="join_name").set_value("Ada Updated")
    at.text_input(key="join_phone").set_value("+234 801 234 5678")
    at.text_input(key="join_email").set_value("ada.updated@example.com")
    at.checkbox(key="join_consent").check()
    for button in at.get("form_submit_button"):
        if button.label == "Join & get my discount":
            button.click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    warnings = " ".join(w.value for w in at.warning)
    assert "already have a profile" in warnings
    assert "No changes have been made yet" in warnings
    assert store.list_customers()[0]["name"] == "Ada Obi"
    assert len(store.list_discount_codes()) == 1

    at.button(key="join_update_confirm").click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert store.list_customers()[0]["name"] == "Ada Updated"
    assert len(store.list_discount_codes()) == 1
    result_html = "\n".join(m.value for m in at.markdown if "join-result" in m.value)
    assert code in result_html
    assert "details are updated" in result_html


def test_crm_ui_customers_page_tiers_and_manual_redeem(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    db = str(tmp_path / "customers_ui.db")
    monkeypatch.setenv("SANDWICH_DB", db)
    seeded = SqliteStore(db, "rest_001", "Fraiche", "fraiche")
    registered = seeded.register_customer(
        name="Ada Obi", phone="0801 234 5678", email="ada@example.com",
        birthday="1995-12-31", consent=True,
    )
    code = registered["discount"]["code"]
    app = os.path.join(APP_DIR, "app.py")
    at = AppTest.from_file(app, default_timeout=120)
    at.run()
    at.session_state["page"] = "Customers"
    at.session_state["authed"] = True
    at.session_state["user"] = "Frainche"
    at.session_state["plan"] = "Growth"
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    markdown = "\n".join(m.value for m in at.markdown)
    assert "Ada Obi" in markdown
    assert "Upcoming birthdays" in markdown
    assert "Segments" in markdown
    download_labels = [b.label for b in at.get("download_button")]
    assert "Download QR SVG" in download_labels
    assert "Download customers CSV" in download_labels

    # Select customer row to show passport (click-to-toggle selection).
    customer_id = registered["customer"]["id"]
    at.session_state["crm_passport_customer_id"] = customer_id
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    markdown = "\n".join(m.value for m in at.markdown)
    assert "Selected customer" in markdown
    assert any(text.label == "Internal notes" for text in at.text_area)
    assert any(button.label == f"Mark {code} redeemed" for button in at.button)

    # Manual redeem from the customer detail works and is one-time.
    for button in at.button:
        if button.label == f"Mark {code} redeemed":
            button.click()
            break
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert seeded.get_customer(registered["customer"]["id"])["discount_status"] == "redeemed"
    # Re-select after rerun to confirm redeemed state is shown.
    at.session_state["crm_passport_customer_id"] = customer_id
    at.run()
    assert not any(button.label == f"Mark {code} redeemed" for button in at.button)

    # A withdrawn-consent customer is omitted from message-template previews.
    seeded.set_customer_consent(registered["customer"]["id"], False)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    captions = " ".join(c.value for c in at.caption)
    assert "No consented customers in this segment" in captions
    assert "omitted from message templates" in captions
    seeded.set_customer_consent(registered["customer"]["id"], True)

    # Starter keeps capture/list/redeem but loses Growth tools.
    at.session_state["plan"] = "Starter"
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    markdown = "\n".join(m.value for m in at.markdown)
    assert "Growth CRM features" in markdown
    assert "Ada Obi" in markdown
    download_labels = [b.label for b in at.get("download_button")]
    assert "Download QR SVG" in download_labels
    assert "Download customers CSV" not in download_labels
    assert not any(text.label == "Internal notes" for text in at.text_area)
    assert "Upcoming birthdays" not in markdown

    # Enterprise aliases are gated on and show the hidden/stubbed automation notice.
    at.session_state["plan"] = "Enterprise"
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    markdown = "\n".join(m.value for m in at.markdown)
    assert "Enterprise automation" in markdown
    assert "Batch sends above are manual" in markdown

def test_receipt_attribution_match_unmatch_and_coverage(tmp_path):
    import pandas as pd
    db = str(tmp_path / "attr.db")
    store = SqliteStore(db, restaurant_id="rest_001", restaurant_name="Fraiche", restaurant_slug="fraiche")
    c1 = store.register_customer(name="Ada", phone="08011111111", email="a@x.com", consent=True, today=date(2026, 5, 1))["customer"]
    c2 = store.register_customer(name="Bola", phone="08022222222", email="b@x.com", consent=True, today=date(2026, 5, 1))["customer"]

    sales = pd.DataFrame([
        {"date": "2026-05-01", "receipt_key": "2026-05-01-1", "receipt": 1, "item_name": "Jollof", "qty": 1, "line_total": 5000},
        {"date": "2026-05-01", "receipt_key": "2026-05-01-1", "receipt": 1, "item_name": "Drink", "qty": 2, "line_total": 2000},
        {"date": "2026-05-02", "receipt_key": "2026-05-02-2", "receipt": 2, "item_name": "Rice", "qty": 1, "line_total": 3000},
    ])
    receipts = CRM.receipt_summaries(sales)
    assert len(receipts) == 2

    match = store.match_transaction(customer_id=c1["id"], receipt_key="2026-05-01-1", receipt_no="1", sale_date="2026-05-01", receipt_total=7000, method="phone_lookup", attributed_by="cashier")
    assert match["status"] == "matched"

    with pytest.raises(CRM.DuplicateAttributionError):
        store.match_transaction(customer_id=c2["id"], receipt_key="2026-05-01-1", receipt_no="1", sale_date="2026-05-01", receipt_total=7000)

    again = store.match_transaction(customer_id=c1["id"], receipt_key="2026-05-01-1", receipt_no="1", sale_date="2026-05-01", receipt_total=7000)
    assert again["status"] == "already_matched"

    attributions = store.list_transaction_attributions(status="matched")
    cov = CRM.attribution_coverage(receipts, attributions)
    assert cov["total_receipts"] == 2
    assert cov["matched_receipts"] == 1
    assert cov["unmatched_receipts"] == 1
    assert cov["matched_sales"] == 7000.0

    history = CRM.customer_purchase_history(sales, attributions, customer_id=c1["id"])
    assert history["receipt_count"] == 1
    assert history["total_spend"] == 7000.0
    assert history["avg_ticket"] == 7000.0
    assert history["last_visit"] == "2026-05-01"
    assert history["top_items"][0]["item_name"] == "Jollof"

    store.unmatch_transaction(int(match["attribution"]["id"]), note="mistake")
    attributions_after = store.list_transaction_attributions(status="matched")
    assert attributions_after == []
    cov2 = CRM.attribution_coverage(receipts, store.list_transaction_attributions())
    assert cov2["matched_receipts"] == 0

    audit = store.customer_history(customer_id=c1["id"])
    actions = [row["action"] for row in audit]
    assert "transaction_matched" in actions
    assert "transaction_unmatched" in actions

def test_receipt_summaries_phone_suggestions_and_linked_segments(tmp_path):
    import pandas as pd
    db = str(tmp_path / "attr2.db")
    store = SqliteStore(db, restaurant_id="rest_001", restaurant_name="Fraiche", restaurant_slug="fraiche")
    c1 = store.register_customer(name="Ada", phone="08011111111", email="a@x.com", consent=True, today=date(2026, 5, 1))["customer"]
    c2 = store.register_customer(name="Bola", phone="08022222222", email="b@x.com", consent=True, today=date(2026, 5, 1))["customer"]

    sales = pd.DataFrame([
        {"date": "2026-05-01", "receipt_key": "2026-05-01-1", "receipt": 1, "item_name": "Jollof", "qty": 1, "line_total": 5000, "customer_phone": "08011111111"},
        {"date": "2026-05-01", "receipt_key": "2026-05-01-1", "receipt": 1, "item_name": "Drink", "qty": 2, "line_total": 2000, "customer_phone": "08011111111"},
        {"date": "2026-05-02", "receipt_key": "2026-05-02-2", "receipt": 2, "item_name": "Rice", "qty": 1, "line_total": 3000, "customer_phone": "08022222222"},
        {"date": "2026-05-03", "receipt_key": "2026-05-03-3", "receipt": 3, "item_name": "Soup", "qty": 1, "line_total": 4000, "customer_phone": "08099999999"},
    ])

    # 1b: stored receipt summaries
    upload_id = store.record_upload("sales.csv", "hash", "2026-05-01", "2026-05-03")
    n = store.replace_transactions(sales, upload_id=upload_id)
    assert n == 4
    summaries = store.list_receipt_summaries(limit=10)
    assert len(summaries) == 3
    assert summaries[0]["receipt_key"] == "2026-05-03-3"

    # 2: phone suggestions (explicit, no guessing)
    suggestions = CRM.suggest_receipt_matches_from_phone(sales, [c1, c2], existing_attributions=[])
    assert suggestions["column"] == "customer_phone"
    assert len(suggestions["suggestions"]) == 2
    assert len(suggestions["unmatched"]) == 1  # 08099999999 no customer
    assert {s["receipt_key"] for s in suggestions["suggestions"]} == {"2026-05-01-1", "2026-05-02-2"}

    # apply one suggestion
    s1 = [s for s in suggestions["suggestions"] if s["receipt_key"] == "2026-05-01-1"][0]
    store.match_transaction(customer_id=s1["customer_id"], receipt_key=s1["receipt_key"], receipt_no=s1["receipt_no"], sale_date=s1["sale_date"], receipt_total=s1["receipt_total"], method="pos_import")

    # 3: linked segments
    attributions = store.list_transaction_attributions(status="matched")
    enriched = CRM.enrich_customers_with_linked_metrics([c1, c2], sales, attributions)
    repeat = CRM.segment_customers(enriched, "linked_repeat")
    no_purchases = CRM.segment_customers(enriched, "linked_no_purchases")
    high_spend = CRM.segment_customers(enriched, "linked_high_spend")
    assert repeat == []  # only 1 linked visit
    assert len(no_purchases) == 1 and no_purchases[0]["id"] == c2["id"]
    assert len(high_spend) == 1 and high_spend[0]["id"] == c1["id"]
