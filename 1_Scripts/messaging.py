"""Batch message delivery providers for Sandwich CRM.

This module owns provider configuration and real delivery via SMTP (email)
or Twilio (WhatsApp/SMS). Streamlit rendering lives in ``3_App``; callers pass
already consent-filtered recipients built by ``crm.build_outreach``.

Credentials come from environment variables or Streamlit secrets and are never
stored in the repository or the SQLite database. Without credentials, senders
raise ``MessagingConfigError`` and the UI keeps honest fallback actions
(click-to-chat links, mailto links, batch CSV) instead of pretending to send.
"""

from __future__ import annotations

import base64
from email.message import EmailMessage
import json
import os
import smtplib
from typing import Any, Callable, Iterable, Mapping
from urllib import request as urlrequest
from urllib.parse import urlencode


class MessagingError(ValueError):
    """Base error for messaging configuration or delivery."""


class MessagingConfigError(MessagingError):
    """The chosen channel has no usable provider configuration."""


def _first_value(
    environ: Mapping[str, str] | None,
    secrets: Mapping[str, Any] | None,
    env_keys: tuple[str, ...],
    secret_keys: tuple[str, ...],
    *,
    section: str | None = None,
    section_keys: tuple[str, ...] = (),
) -> str:
    if environ:
        for key in env_keys:
            value = str(environ.get(key) or "").strip()
            if value:
                return value
    if secrets is not None:
        for key in secret_keys:
            try:
                value = secrets.get(key) if hasattr(secrets, "get") else secrets[key]
            except Exception:
                value = None
            if value is not None and str(value).strip():
                return str(value).strip()
        if section:
            try:
                block = secrets.get(section) if hasattr(secrets, "get") else secrets[section]
            except Exception:
                block = None
            if isinstance(block, Mapping):
                for key in section_keys:
                    value = block.get(key)
                    if value is not None and str(value).strip():
                        return str(value).strip()
    return ""


def _as_bool(value: Any, default: bool) -> bool:
    if value is None or str(value).strip() == "":
        return default
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def load_messaging_config(
    environ: Mapping[str, str] | None = None,
    secrets: Mapping[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    """Return provider configuration from env/secrets with safe defaults.

    Environment variables use the ``SANDWICH_`` prefix. Streamlit secrets may
    use either the lower-case flat key (``smtp_host``) or a nested table
    (``[smtp] host = ...``). Never logs or returns config anywhere public.
    """
    environ = os.environ if environ is None else environ
    port_text = _first_value(
        environ, secrets,
        ("SANDWICH_SMTP_PORT",), ("smtp_port", "SANDWICH_SMTP_PORT"),
        section="smtp", section_keys=("port",),
    )
    try:
        port = int(port_text) if port_text else 587
    except ValueError:
        port = 587
    ssl_text = _first_value(
        environ, secrets,
        ("SANDWICH_SMTP_SSL",), ("smtp_ssl", "SANDWICH_SMTP_SSL"),
        section="smtp", section_keys=("ssl",),
    )
    starttls_text = _first_value(
        environ, secrets,
        ("SANDWICH_SMTP_STARTTLS",), ("smtp_starttls", "SANDWICH_SMTP_STARTTLS"),
        section="smtp", section_keys=("starttls",),
    )
    smtp_ssl = _as_bool(ssl_text, port == 465)
    return {
        "smtp": {
            "host": _first_value(
                environ, secrets,
                ("SANDWICH_SMTP_HOST",), ("smtp_host", "SANDWICH_SMTP_HOST"),
                section="smtp", section_keys=("host",),
            ),
            "port": port,
            "user": _first_value(
                environ, secrets,
                ("SANDWICH_SMTP_USER",), ("smtp_user", "SANDWICH_SMTP_USER"),
                section="smtp", section_keys=("user", "username"),
            ),
            "password": _first_value(
                environ, secrets,
                ("SANDWICH_SMTP_PASSWORD",), ("smtp_password", "SANDWICH_SMTP_PASSWORD"),
                section="smtp", section_keys=("password",),
            ),
            "from": _first_value(
                environ, secrets,
                ("SANDWICH_SMTP_FROM",), ("smtp_from", "SANDWICH_SMTP_FROM"),
                section="smtp", section_keys=("from", "from_address"),
            ),
            "starttls": _as_bool(starttls_text, not smtp_ssl),
            "ssl": smtp_ssl,
        },
        "twilio": {
            "account_sid": _first_value(
                environ, secrets,
                ("SANDWICH_TWILIO_ACCOUNT_SID",),
                ("twilio_account_sid", "SANDWICH_TWILIO_ACCOUNT_SID"),
                section="twilio", section_keys=("account_sid", "sid"),
            ),
            "auth_token": _first_value(
                environ, secrets,
                ("SANDWICH_TWILIO_AUTH_TOKEN",),
                ("twilio_auth_token", "SANDWICH_TWILIO_AUTH_TOKEN"),
                section="twilio", section_keys=("auth_token", "token"),
            ),
            "sms_from": _first_value(
                environ, secrets,
                ("SANDWICH_TWILIO_SMS_FROM",),
                ("twilio_sms_from", "SANDWICH_TWILIO_SMS_FROM"),
                section="twilio", section_keys=("sms_from", "from"),
            ),
            "whatsapp_from": _first_value(
                environ, secrets,
                ("SANDWICH_TWILIO_WHATSAPP_FROM",),
                ("twilio_whatsapp_from", "SANDWICH_TWILIO_WHATSAPP_FROM"),
                section="twilio", section_keys=("whatsapp_from",),
            ),
        },
    }


def apply_sender_overrides(
    config: Mapping[str, Any] | None,
    sender: Mapping[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    """Apply per-restaurant sender identity over platform provider config.

    Provider credentials (SMTP host/user/password, Twilio SID/token) stay
    platform-level. Sender identity (from/reply-to/WhatsApp/SMS number) can be
    set per restaurant so each restaurant messages from its own official details.
    """
    cfg = {
        "smtp": dict((config or {}).get("smtp") or {}),
        "twilio": dict((config or {}).get("twilio") or {}),
    }
    sender = sender or {}
    sender_name = str(sender.get("sender_name") or "").strip()
    email_from = str(sender.get("email_from") or "").strip()
    reply_to = str(sender.get("reply_to") or "").strip()
    sms_from = str(sender.get("sms_from") or "").strip()
    whatsapp_from = str(sender.get("whatsapp_from") or "").strip()

    if email_from:
        cfg["smtp"]["from"] = email_from
    elif sender_name and cfg["smtp"].get("from") and "@" in str(cfg["smtp"]["from"]):
        # Keep configured address but present as restaurant name.
        addr = str(cfg["smtp"]["from"]).strip()
        if "<" not in addr:
            cfg["smtp"]["from"] = f"{sender_name} <{addr}>"
    if reply_to:
        cfg["smtp"]["reply_to"] = reply_to
    if sms_from:
        cfg["twilio"]["sms_from"] = sms_from
    if whatsapp_from:
        cfg["twilio"]["whatsapp_from"] = whatsapp_from
    cfg["smtp"]["sender_name"] = sender_name
    return cfg


def channel_status(config: Mapping[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Return configured/label/detail for each outreach channel."""
    cfg = config or {}
    smtp = cfg.get("smtp") or {}
    twilio = cfg.get("twilio") or {}
    email_ok = bool(smtp.get("host") and smtp.get("from"))
    wa_ok = bool(
        twilio.get("account_sid") and twilio.get("auth_token")
        and twilio.get("whatsapp_from")
    )
    sms_ok = bool(
        twilio.get("account_sid") and twilio.get("auth_token")
        and twilio.get("sms_from")
    )
    return {
        "email": {
            "label": "Email",
            "configured": email_ok,
            "detail": (
                f"SMTP ready ({smtp.get('host')}) as {smtp.get('from')}"
                if email_ok else
                "Set SANDWICH_SMTP_HOST and a sender/from address to send email."
            ),
        },
        "whatsapp": {
            "label": "WhatsApp",
            "configured": wa_ok,
            "detail": (
                f"Twilio WhatsApp sender ready ({twilio.get('whatsapp_from')})"
                if wa_ok else
                "Set Twilio SID/token and a WhatsApp sender number for this restaurant."
            ),
        },
        "sms": {
            "label": "SMS",
            "configured": sms_ok,
            "detail": (
                f"Twilio SMS sender ready ({twilio.get('sms_from')})"
                if sms_ok else
                "Set Twilio SID/token and an SMS sender number for this restaurant."
            ),
        },
    }


def _summary(results: list[dict[str, Any]], channel: str) -> dict[str, Any]:
    return {
        "channel": channel,
        "sent": sum(1 for row in results if row["status"] == "sent"),
        "failed": sum(1 for row in results if row["status"] == "failed"),
        "skipped": sum(1 for row in results if row["status"] == "skipped"),
        "results": results,
    }


def _result(
    recipient: Mapping[str, Any],
    *,
    channel: str,
    target: str,
    status: str,
    provider_id: str = "",
    error: str = "",
) -> dict[str, Any]:
    return {
        "customer_id": recipient.get("customer_id"),
        "name": recipient.get("name") or "",
        "channel": channel,
        "recipient": target,
        "status": status,
        "provider_id": provider_id,
        "error": error[:500],
    }


def _smtp_send(message: EmailMessage, smtp_conf: Mapping[str, Any]) -> str:
    host = str(smtp_conf["host"])
    port = int(smtp_conf.get("port") or 587)
    timeout = 20
    if smtp_conf.get("ssl"):
        server: smtplib.SMTP = smtplib.SMTP_SSL(host, port, timeout=timeout)
    else:
        server = smtplib.SMTP(host, port, timeout=timeout)
    try:
        server.ehlo()
        if not smtp_conf.get("ssl") and smtp_conf.get("starttls"):
            server.starttls()
            server.ehlo()
        user = str(smtp_conf.get("user") or "")
        password = str(smtp_conf.get("password") or "")
        if user:
            server.login(user, password)
        server.send_message(message)
    finally:
        try:
            server.quit()
        except Exception:
            pass
    return str(message.get("Message-ID") or "smtp")


def send_email_batch(
    recipients: Iterable[Mapping[str, Any]],
    config: Mapping[str, Any],
    *,
    transport: Callable[[EmailMessage, Mapping[str, Any]], str] | None = None,
) -> dict[str, Any]:
    """Send a batch of personalised emails via SMTP.

    A recipient without an email address is explicitly marked skipped. A
    failure for one recipient is captured and does not stop the rest.
    """
    smtp_conf = (config or {}).get("smtp") or {}
    if not (smtp_conf.get("host") and smtp_conf.get("from")):
        raise MessagingConfigError(
            "Email sending is not configured. Set SANDWICH_SMTP_HOST and "
            "SANDWICH_SMTP_FROM (plus user/password if required)."
        )
    sender: Callable[[EmailMessage, Mapping[str, Any]], str] = transport or _smtp_send
    results: list[dict[str, Any]] = []
    for row in recipients:
        email = str(row.get("email") or "").strip()
        if not email or "@" not in email:
            results.append(_result(row, channel="email", target=email, status="skipped",
                                   error="No email address"))
            continue
        message = EmailMessage()
        message["From"] = str(smtp_conf["from"])
        message["To"] = email
        message["Subject"] = str(row.get("subject") or "Message from Sandwich")
        reply_to = str(smtp_conf.get("reply_to") or "").strip()
        if reply_to:
            message["Reply-To"] = reply_to
        message.set_content(str(row.get("message") or ""))
        try:
            provider_id = sender(message, smtp_conf) or "smtp"
        except Exception as exc:
            results.append(_result(row, channel="email", target=email, status="failed",
                                   error=f"{type(exc).__name__}: {exc}"))
        else:
            results.append(_result(row, channel="email", target=email, status="sent",
                                   provider_id=str(provider_id)))
    return _summary(results, "email")


def _twilio_send(payload: Mapping[str, str], conf: Mapping[str, Any]) -> str:
    sid = str(conf["account_sid"])
    token = str(conf["auth_token"])
    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    data = urlencode({
        "To": payload["To"],
        "From": payload["From"],
        "Body": payload["Body"],
    }).encode("utf-8")
    auth = base64.b64encode(f"{sid}:{token}".encode("utf-8")).decode("ascii")
    req = urlrequest.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Basic {auth}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    with urlrequest.urlopen(req, timeout=20) as response:
        body = response.read().decode("utf-8")
    parsed = json.loads(body)
    return str(parsed.get("sid") or "twilio")


def send_twilio_batch(
    recipients: Iterable[Mapping[str, Any]],
    config: Mapping[str, Any],
    *,
    channel: str = "whatsapp",
    transport: Callable[[Mapping[str, str], Mapping[str, Any]], str] | None = None,
) -> dict[str, Any]:
    """Send a batch via Twilio WhatsApp or SMS REST API."""
    if channel not in ("whatsapp", "sms"):
        raise MessagingConfigError("Twilio channel must be 'whatsapp' or 'sms'.")
    conf = (config or {}).get("twilio") or {}
    from_key = "whatsapp_from" if channel == "whatsapp" else "sms_from"
    from_number = str(conf.get(from_key) or "").strip()
    if not (conf.get("account_sid") and conf.get("auth_token") and from_number):
        env_name = "WHATSAPP_FROM" if channel == "whatsapp" else "SMS_FROM"
        raise MessagingConfigError(
            f"{channel.title()} sending is not configured. Set "
            f"SANDWICH_TWILIO_ACCOUNT_SID, SANDWICH_TWILIO_AUTH_TOKEN and "
            f"SANDWICH_TWILIO_{env_name}."
        )
    if channel == "whatsapp" and not from_number.startswith("whatsapp:"):
        from_number = f"whatsapp:{from_number}"
    sender: Callable[[Mapping[str, str], Mapping[str, Any]], str] = transport or _twilio_send
    provider_conf = {
        "account_sid": str(conf["account_sid"]),
        "auth_token": str(conf["auth_token"]),
    }
    results: list[dict[str, Any]] = []
    for row in recipients:
        phone = str(row.get("phone") or "").strip()
        if not phone:
            results.append(_result(row, channel=channel, target=phone, status="skipped",
                                   error="No phone number"))
            continue
        target = f"whatsapp:{phone}" if channel == "whatsapp" else phone
        payload = {
            "To": target,
            "From": from_number,
            "Body": str(row.get("message") or ""),
        }
        try:
            provider_id = sender(payload, provider_conf) or "twilio"
        except Exception as exc:
            results.append(_result(row, channel=channel, target=target, status="failed",
                                   error=f"{type(exc).__name__}: {exc}"))
        else:
            results.append(_result(row, channel=channel, target=target, status="sent",
                                   provider_id=str(provider_id)))
    return _summary(results, channel)


def send_batch(
    recipients: Iterable[Mapping[str, Any]],
    config: Mapping[str, Any],
    *,
    channel: str,
    transport: Callable[..., str] | None = None,
) -> dict[str, Any]:
    """Dispatch a batch to the selected provider channel."""
    rows = [dict(row) for row in recipients]
    if channel == "email":
        return send_email_batch(rows, config, transport=transport)
    if channel in ("whatsapp", "sms"):
        return send_twilio_batch(rows, config, channel=channel, transport=transport)
    raise MessagingConfigError(f"Unsupported outreach channel: {channel}")
