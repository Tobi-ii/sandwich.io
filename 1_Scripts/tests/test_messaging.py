"""Batch outreach, messaging providers and CRM UX regression tests."""

from __future__ import annotations

import csv
import io
import os
import sys

import pytest

SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT = os.path.abspath(os.path.join(SCRIPTS, ".."))
APP_DIR = os.path.join(ROOT, "3_App")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, APP_DIR)

import crm as CRM  # noqa: E402
import messaging as MSG  # noqa: E402
from sqlite_store import SqliteStore  # noqa: E402


def _store(tmp_path, name="outreach.db"):
    return SqliteStore(
        str(tmp_path / name),
        restaurant_id="rest_001",
        restaurant_name="Fraiche",
        restaurant_slug="fraiche",
    )


def _seed(store):
    first = store.register_customer(
        name="Ada Obi", phone="0801 234 5678", email="ada@example.com",
        birthday="1995-12-31", consent=True,
    )
    second = store.register_customer(
        name="Bola Ade", phone="0809 876 5432", email="bola@example.com",
        birthday=None, consent=True,
    )
    store.set_customer_consent(second["customer"]["id"], False)
    return first, second


# ---- Config -------------------------------------------------------------

def test_apply_sender_overrides_preserves_platform_credentials():
    base = MSG.load_messaging_config(
        {
            "SANDWICH_SMTP_HOST": "smtp.example.com",
            "SANDWICH_SMTP_USER": "u",
            "SANDWICH_SMTP_PASSWORD": "p",
            "SANDWICH_SMTP_FROM": "default@example.com",
            "SANDWICH_TWILIO_ACCOUNT_SID": "AC123",
            "SANDWICH_TWILIO_AUTH_TOKEN": "tok",
            "SANDWICH_TWILIO_WHATSAPP_FROM": "+15550002",
        },
        {},
    )
    merged = MSG.apply_sender_overrides(base, {
        "sender_name": "Fraiche",
        "email_from": "Fraiche <hello@fraiche.com>",
        "reply_to": "hello@fraiche.com",
        "whatsapp_from": "whatsapp:+2348000000000",
    })
    assert merged["smtp"]["host"] == "smtp.example.com"
    assert merged["smtp"]["user"] == "u"
    assert merged["smtp"]["password"] == "p"
    assert merged["smtp"]["from"] == "Fraiche <hello@fraiche.com>"
    assert merged["smtp"]["reply_to"] == "hello@fraiche.com"
    assert merged["twilio"]["account_sid"] == "AC123"
    assert merged["twilio"]["auth_token"] == "tok"
    assert merged["twilio"]["whatsapp_from"] == "whatsapp:+2348000000000"
    status = MSG.channel_status(merged)
    assert status["email"]["configured"]
    assert status["whatsapp"]["configured"]
    assert "Fraiche <hello@fraiche.com>" in status["email"]["detail"]


def test_messaging_config_from_env_and_nested_secrets():
    env = {
        "SANDWICH_SMTP_HOST": "smtp.example.com",
        "SANDWICH_SMTP_PORT": "465",
        "SANDWICH_SMTP_USER": "u",
        "SANDWICH_SMTP_PASSWORD": "p",
        "SANDWICH_SMTP_FROM": "hello@example.com",
        "SANDWICH_TWILIO_ACCOUNT_SID": "AC123",
        "SANDWICH_TWILIO_AUTH_TOKEN": "tok",
        "SANDWICH_TWILIO_SMS_FROM": "+15550001",
        "SANDWICH_TWILIO_WHATSAPP_FROM": "+15550002",
    }
    config = MSG.load_messaging_config(env, {})
    assert config["smtp"]["host"] == "smtp.example.com"
    assert config["smtp"]["port"] == 465 and config["smtp"]["ssl"] is True
    assert config["smtp"]["from"] == "hello@example.com"
    assert config["twilio"]["account_sid"] == "AC123"
    status = MSG.channel_status(config)
    assert status["email"]["configured"] and status["sms"]["configured"]
    assert status["whatsapp"]["configured"]

    secrets = {
        "smtp": {"host": "smtp.sec.test", "from": "sec@example.com", "port": 587},
        "twilio": {"account_sid": "AC9", "auth_token": "t", "sms_from": "+1555"},
    }
    config = MSG.load_messaging_config({}, secrets)
    assert config["smtp"]["host"] == "smtp.sec.test"
    assert config["smtp"]["port"] == 587 and config["smtp"]["starttls"] is True
    assert config["twilio"]["sms_from"] == "+1555"
    assert MSG.channel_status(config)["sms"]["configured"]
    assert MSG.channel_status(config)["email"]["configured"]
    # An empty config reports every channel unconfigured.
    empty = MSG.channel_status(MSG.load_messaging_config({}, {}))
    assert not any(item["configured"] for item in empty.values())


# ---- Outreach builder and CSV ------------------------------------------

def test_build_outreach_filters_consent_and_uses_live_codes():
    customers = [
        {
            "id": 1, "name": "Ada Obi", "phone": "+2348012345678",
            "email": "ada@example.com", "consent": True,
            "discount_code": "FRA-ABC123", "discount_status": "issued",
            "discount_label": "30% off your next meal",
        },
        {
            "id": 2, "name": "Bola Ade", "phone": "+2348098765432",
            "email": "bola@example.com", "consent": False,
            "discount_code": "FRA-DEF456", "discount_status": "issued",
            "discount_label": "30% off your next meal",
        },
        {
            "id": 3, "name": "Chidi Eze", "phone": "+2347011111111",
            "email": "chidi@example.com", "consent": True,
            "discount_code": "FRA-GHI789", "discount_status": "redeemed",
            "discount_label": "30% off your next meal",
        },
    ]
    outreach = CRM.build_outreach(
        customers, "win_back", restaurant_name="Fraiche",
        offer_label="30% off your next meal",
    )
    assert outreach["excluded_no_consent"] == 1
    assert [row["name"] for row in outreach["recipients"]] == ["Ada Obi", "Chidi Eze"]
    ada, chidi = outreach["recipients"]
    assert "we'd love to see you again at Fraiche" in ada["message"]
    assert "FRA-ABC123" in ada["message"]
    assert "FRA-GHI789" not in chidi["message"]
    assert ada["subject"] == "We miss you at Fraiche"
    assert ada["whatsapp_url"].startswith("https://wa.me/2348012345678?text=")
    assert ada["mailto_url"].startswith("mailto:ada@example.com?subject=")
    assert chidi["mailto_url"].startswith("mailto:chidi@example.com?subject=")

    csv_result = CRM.build_outreach_csv(
        outreach["recipients"], channel="whatsapp", restaurant_slug="fraiche"
    )
    assert csv_result["filename"] == "sandwich_fraiche_whatsapp_outreach.csv"
    parsed = list(csv.DictReader(io.StringIO(csv_result["bytes"].decode("utf-8-sig"))))
    assert [row["name"] for row in parsed] == ["Ada Obi", "Chidi Eze"]
    assert parsed[0]["channel"] == "whatsapp"
    assert parsed[0]["message"] == ada["message"]


# ---- Providers ----------------------------------------------------------

def test_email_batch_sends_skips_and_records_failures():
    config = MSG.load_messaging_config(
        {
            "SANDWICH_SMTP_HOST": "smtp.example.com",
            "SANDWICH_SMTP_FROM": "hello@example.com",
        },
        {},
    )
    recipients = [
        {"customer_id": 1, "name": "Ada", "email": "ada@example.com",
         "subject": "Hi", "message": "Hello Ada"},
        {"customer_id": 2, "name": "NoEmail", "email": "",
         "subject": "Hi", "message": "Hello"},
        {"customer_id": 3, "name": "Boom", "email": "boom@example.com",
         "subject": "Hi", "message": "Boom"},
    ]

    def fake_transport(message, smtp_conf):
        assert smtp_conf["host"] == "smtp.example.com"
        if message["To"] == "boom@example.com":
            raise RuntimeError("mailbox unavailable")
        return f"id-{message['To']}"

    summary = MSG.send_batch(recipients, config, channel="email", transport=fake_transport)
    assert summary["channel"] == "email"
    assert (summary["sent"], summary["failed"], summary["skipped"]) == (1, 1, 1)
    statuses = {row["name"]: row["status"] for row in summary["results"]}
    assert statuses == {"Ada": "sent", "NoEmail": "skipped", "Boom": "failed"}
    failed = [row for row in summary["results"] if row["status"] == "failed"][0]
    assert "mailbox unavailable" in failed["error"]
    sent = [row for row in summary["results"] if row["status"] == "sent"][0]
    assert sent["provider_id"] == "id-ada@example.com"

    with pytest.raises(MSG.MessagingConfigError):
        MSG.send_email_batch(recipients, MSG.load_messaging_config({}, {}))


def test_twilio_whatsapp_and_sms_payloads_and_errors():
    config = MSG.load_messaging_config(
        {
            "SANDWICH_TWILIO_ACCOUNT_SID": "AC1",
            "SANDWICH_TWILIO_AUTH_TOKEN": "tok",
            "SANDWICH_TWILIO_WHATSAPP_FROM": "+15550002",
            "SANDWICH_TWILIO_SMS_FROM": "+15550001",
        },
        {},
    )
    recipients = [
        {"customer_id": 1, "name": "Ada", "phone": "+2348012345678",
         "message": "Hello Ada"},
        {"customer_id": 2, "name": "Bad", "phone": "+2348098765432",
         "message": "Hello Bad"},
    ]
    calls = []

    def fake_transport(payload, provider_conf):
        calls.append((dict(payload), dict(provider_conf)))
        if payload["To"].endswith("98765432"):
            raise RuntimeError("provider down")
        return "SM123"

    wa = MSG.send_batch(
        recipients, config, channel="whatsapp", transport=fake_transport
    )
    assert (wa["sent"], wa["failed"], wa["skipped"]) == (1, 1, 0)
    assert calls[0][0]["To"] == "whatsapp:+2348012345678"
    assert calls[0][0]["From"] == "whatsapp:+15550002"
    assert calls[0][1] == {"account_sid": "AC1", "auth_token": "tok"}

    sms = MSG.send_batch(recipients, config, channel="sms", transport=fake_transport)
    assert sms["channel"] == "sms"
    assert calls[-2][0]["To"] == "+2348012345678"
    assert calls[-2][0]["From"] == "+15550001"

    with pytest.raises(MSG.MessagingConfigError):
        MSG.send_batch(recipients, MSG.load_messaging_config({}, {}), channel="sms")
    with pytest.raises(MSG.MessagingConfigError):
        MSG.send_batch(recipients, config, channel="carrier-pigeon")


# ---- Message log --------------------------------------------------------

def test_sender_settings_are_tenant_scoped(tmp_path):
    db = str(tmp_path / "sender.db")
    a = _store(tmp_path, "sender_a.db")
    b = SqliteStore(db, "rest_b", "Other", "other")
    a2 = SqliteStore(db, "rest_a", "Fraiche", "fraiche")
    saved = a2.set_message_sender_settings(
        sender_name="Fraiche",
        email_from="Fraiche <hello@fraiche.com>",
        reply_to="hello@fraiche.com",
        whatsapp_from="whatsapp:+2348000000000",
    )
    assert saved["email_from"] == "Fraiche <hello@fraiche.com>"
    assert a2.get_message_sender_settings()["whatsapp_from"] == "whatsapp:+2348000000000"
    assert b.get_message_sender_settings()["email_from"] == ""
    # Clearing works
    a2.set_message_sender_settings(email_from="")
    assert a2.get_message_sender_settings()["email_from"] == ""


def test_message_log_is_persistent_tenant_scoped_and_validated(tmp_path):
    db = str(tmp_path / "log.db")
    tenant_a = SqliteStore(db, "rest_a", "Restaurant A", "rest-a")
    tenant_b = SqliteStore(db, "rest_b", "Restaurant B", "rest-b")
    registered = tenant_a.register_customer(
        name="Ada", phone="0801 234 5678", email="ada@example.com",
        birthday=None, consent=True,
    )
    customer_id = registered["customer"]["id"]
    entry = tenant_a.log_message(
        customer_id, "email", "welcome", "ada@example.com", "sent",
        provider_id="msg-1",
    )
    assert entry["restaurant_id"] == "rest_a"
    assert entry["status"] == "sent" and entry["provider_id"] == "msg-1"
    tenant_a.log_message(
        customer_id, "whatsapp", "birthday", "+2348012345678", "failed",
        error="provider down",
    )
    logged = tenant_a.list_message_log()
    assert [row["status"] for row in logged] == ["failed", "sent"]
    assert tenant_b.list_message_log() == []

    with pytest.raises(CRM.CrmValidationError):
        tenant_a.log_message(customer_id, "pigeon", "welcome", "x", "sent")
    with pytest.raises(CRM.CrmValidationError):
        tenant_a.log_message(customer_id, "email", "welcome", "x", "unknown")
    with pytest.raises(CRM.CrmValidationError):
        tenant_a.log_message(customer_id, "email", "missing", "x", "sent")
    with pytest.raises(CRM.CustomerNotFoundError):
        tenant_b.log_message(customer_id, "email", "welcome", "x", "sent")


# ---- Loader and UI ------------------------------------------------------

def test_loader_assemble_mode_markup_and_css():
    from loader import loader_html
    from theme import CSS

    split = loader_html("Splitting…")
    assemble = loader_html("Gathering…", mode="assemble")
    assert "ldr-mode-split" in split
    assert "ldr-mode-assemble" in assemble
    assert "ldr-top-assemble" in CSS
    assert "ldr-mode-assemble .ldr-top" in CSS


def test_crm_ui_template_switching_refresh_passport_and_batch(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    import messaging as messaging_lib

    db = str(tmp_path / "ux_ui.db")
    monkeypatch.setenv("SANDWICH_DB", db)
    monkeypatch.setenv("SANDWICH_SMTP_HOST", "smtp.test")
    monkeypatch.setenv("SANDWICH_SMTP_FROM", "hello@example.com")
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

    # Passport panel sits beside the book and marks the selected customer.
    customer_id = registered["customer"]["id"]
    at.session_state["crm_passport_customer_id"] = customer_id
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    markdown = "\n".join(m.value for m in at.markdown)
    assert "crm-passport-card" in markdown
    assert "Selected customer" in markdown

    # Template preview changes with the selected template.
    assert any(code in c.value for c in at.code)
    at.selectbox(key="crm_template").select("win_back")
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    preview_codes = "\n".join(c.value for c in at.code)
    assert "we'd love to see you again at Fraiche" in preview_codes
    assert "Happy birthday, Ada Obi!" not in preview_codes
    at.selectbox(key="crm_template").select("birthday")
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    preview_codes = "\n".join(c.value for c in at.code)
    assert "Happy birthday, Ada Obi!" in preview_codes
    assert "we'd love to see you again at Fraiche" not in preview_codes

    # New signup from another session appears after the in-page refresh.
    seeded.register_customer(
        name="Bola New", phone="0809 876 5432", email="bola@example.com",
        birthday=None, consent=True,
    )
    assert "Bola New" not in "\n".join(m.value for m in at.markdown)
    at.button(key="crm_refresh").click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert "Bola New" in "\n".join(m.value for m in at.markdown)

    # Batch outreach sends through the provider and logs every result.
    stubbed_results = {
        "channel": "email",
        "sent": 2,
        "failed": 0,
        "skipped": 0,
        "results": [
            {"customer_id": 1, "name": "Ada Obi", "channel": "email",
             "recipient": "ada@example.com", "status": "sent",
             "provider_id": "id-1", "error": ""},
            {"customer_id": 2, "name": "Bola New", "channel": "email",
             "recipient": "bola@example.com", "status": "sent",
             "provider_id": "id-2", "error": ""},
        ],
    }
    calls = []

    def fake_send_batch(recipients, config, *, channel, transport=None):
        calls.append((list(recipients), channel))
        return stubbed_results

    monkeypatch.setattr(messaging_lib, "send_batch", fake_send_batch)
    at.selectbox(key="crm_outreach_template").select("birthday")
    at.selectbox(key="crm_outreach_channel").select("email")
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert "Send a batch" in "\n".join(m.value for m in at.markdown)
    assert any(b.label == "Download outreach CSV" for b in at.get("download_button"))
    at.checkbox(key="crm_outreach_confirm").check()
    at.run()
    at.button(key="crm_outreach_send").click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert calls and calls[0][1] == "email"
    assert len(calls[0][0]) == 2
    log = seeded.list_message_log()
    assert len(log) == 2
    assert {row["status"] for row in log} == {"sent"}
    assert {row["channel"] for row in log} == {"email"}
    assert any(
        "Batch finished: 2 sent, 0 failed, 0 skipped." in s.value
        for s in at.success
    )
    markdown = "\n".join(m.value for m in at.markdown)
    assert "Recent sends" in markdown
