"""Customer CRM domain logic (Sandwich customer layer, single-demo tenant).

This module contains the pure rules for customer capture, consent, phone
normalisation, duplicate handling, discount offers, birthday/segment helpers,
copyable message templates, CSV export, plan gating and QR generation.

Persistence lives in ``sqlite_store.py``; Streamlit rendering lives in
``3_App``. Nothing here imports Streamlit or knows about a browser.
"""

from __future__ import annotations

import calendar
import csv
import io
import json
import re
import secrets
from datetime import date, datetime, timedelta
from typing import Any, Iterable, Mapping
from urllib.parse import quote, urlencode

DEFAULT_DISCOUNT_PERCENT = 30.0
DEFAULT_OFFER_LABEL = "30% off your next meal"

# The app's existing plan names map onto the three CRM tiers. "Pro" is the
# middle tier (Growth CRM); Enterprise/Executive remains available for future
# plans and is intentionally stubbed in the UI for now.
PLAN_ALIASES: dict[str, str] = {
    "starter": "starter",
    "basic": "starter",
    "growth": "growth",
    "pro": "growth",
    "enterprise": "enterprise",
    "executive": "enterprise",
}

FEATURE_TIERS: dict[str, frozenset[str]] = {
    "starter": frozenset({
        "qr_signup",
        "discount_codes",
        "customer_list",
        "customer_search",
        "manual_redeem",
    }),
    "growth": frozenset({
        "qr_signup",
        "discount_codes",
        "customer_list",
        "customer_search",
        "manual_redeem",
        "birthdays",
        "segments",
        "message_templates",
        "csv_export",
        "notes_tags",
    }),
    "enterprise": frozenset({
        "qr_signup",
        "discount_codes",
        "customer_list",
        "customer_search",
        "manual_redeem",
        "birthdays",
        "segments",
        "message_templates",
        "csv_export",
        "notes_tags",
        "automation",
        "multi_outlet",
        "team_roles",
        "pos_linkage",
        "advanced_rules",
    }),
}

FEATURE_LABELS: dict[str, str] = {
    "qr_signup": "QR signup",
    "discount_codes": "Discount codes",
    "customer_list": "Customer list",
    "customer_search": "Customer search",
    "manual_redeem": "Manual redemption",
    "birthdays": "Birthdays & upcoming list",
    "segments": "Segments & groups",
    "message_templates": "Message templates",
    "csv_export": "CSV export",
    "notes_tags": "Notes & tags",
    "automation": "Automated messaging",
    "multi_outlet": "Multi-outlet",
    "team_roles": "Team roles",
    "pos_linkage": "POS/receipt linkage",
    "advanced_rules": "Advanced rules",
}

MESSAGE_TEMPLATES: dict[str, dict[str, str]] = {
    "welcome": {
        "label": "Welcome offer",
        "template": (
            "Hi {name}, welcome to {restaurant}! Enjoy {offer}.{code_line} "
            "Show this message at the table."
        ),
    },
    "birthday": {
        "label": "Birthday wish",
        "template": (
            "Happy birthday, {name}! Celebrate at {restaurant} with {offer}.{code_line} "
            "We would love to see you."
        ),
    },
    "win_back": {
        "label": "We miss you",
        "template": (
            "Hi {name}, we'd love to see you again at {restaurant}. "
            "Enjoy {offer}.{code_line} Show this message at the table."
        ),
    },
}

CUSTOMER_CSV_COLUMNS: tuple[str, ...] = (
    "customer_id",
    "name",
    "phone",
    "email",
    "birthday",
    "consent",
    "notes",
    "tags",
    "joined_at",
    "discount_code",
    "discount_label",
    "discount_status",
    "discount_redeemed_at",
)


class CrmValidationError(ValueError):
    """A customer field or CRM request is invalid."""


class CustomerNotFoundError(CrmValidationError):
    """The requested customer does not belong to this restaurant."""


class DuplicateCustomerError(CrmValidationError):
    """A customer with this normalised phone already exists."""

    def __init__(self, existing: Mapping[str, Any]):
        self.existing = dict(existing)
        phone = self.existing.get("phone") or self.existing.get("phone_normalized") or ""
        super().__init__(
            f"This phone number is already registered for this restaurant ({phone}). "
            "No changes were made."
        )


class DiscountError(ValueError):
    """Base error for discount-code operations."""


class DiscountNotFoundError(DiscountError):
    """The discount code does not exist for this restaurant."""


class DiscountStateError(DiscountError):
    """The discount code is not in a redeemable state."""

    def __init__(self, message: str, *, status: str | None = None):
        self.status = status
        super().__init__(message)


# ---- Plan gating ---------------------------------------------------------

def plan_tier(plan: str | None) -> str:
    """Return ``starter``, ``growth`` or ``enterprise`` for a plan name."""
    key = str(plan or "").strip().lower()
    return PLAN_ALIASES.get(key, "starter")


def feature_enabled(plan: str | None, feature: str) -> bool:
    """Return True when the restaurant's plan includes ``feature``."""
    return feature in FEATURE_TIERS[plan_tier(plan)]


def features_for(plan: str | None) -> frozenset[str]:
    """Return the feature set for a plan name."""
    return FEATURE_TIERS[plan_tier(plan)]


# ---- Normalisation and validation ---------------------------------------

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_name(value: Any) -> str:
    name = " ".join(str(value or "").strip().split())
    if len(name) < 2:
        raise CrmValidationError("Enter the customer's name (at least 2 characters).")
    if len(name) > 120:
        raise CrmValidationError("Customer name must be 120 characters or fewer.")
    return name


def normalize_phone(value: Any, *, default_country: str = "NG") -> str:
    """Normalise a phone number to E.164-like ``+234...`` for duplicate checks.

    Nigerian local numbers (``080...``), bare 10-digit numbers and numbers
    already starting with ``234`` map to ``+234...``. Explicit international
    numbers retain their country code with a leading ``+``.
    """
    raw = str(value or "").strip()
    if not raw:
        raise CrmValidationError("Enter a phone number.")
    has_plus = raw.startswith("+")
    digits = re.sub(r"\D", "", raw)
    if not digits:
        raise CrmValidationError("Phone number must contain digits.")
    country = str(default_country or "NG").strip().upper()
    if country == "NG":
        if digits.startswith("234"):
            national = digits[3:]
            if national.startswith("0") and len(national) == 11:
                national = national[1:]
            if len(national) != 10 or national[0] not in "789":
                raise CrmValidationError(
                    "Enter a valid Nigerian phone number, for example 0801 234 5678."
                )
            return "+234" + national
        if digits.startswith("0"):
            if len(digits) != 11:
                raise CrmValidationError(
                    "Enter a valid Nigerian phone number, for example 0801 234 5678."
                )
            return "+234" + digits[1:]
        if len(digits) == 10 and digits[0] in "789":
            return "+234" + digits
        if has_plus and 8 <= len(digits) <= 15:
            return "+" + digits
        raise CrmValidationError(
            "Enter a valid phone number, for example 0801 234 5678 or +234 801 234 5678."
        )
    if not (7 <= len(digits) <= 15):
        raise CrmValidationError("Enter a valid phone number (7 to 15 digits).")
    return "+" + digits


def normalize_email(value: Any) -> str:
    email = str(value or "").strip().lower()
    if not email or len(email) > 254 or not _EMAIL_RE.match(email):
        raise CrmValidationError("Enter a valid email address.")
    return email


def parse_birthday(value: Any, *, today: date | None = None) -> str | None:
    """Validate an optional birthday and return ISO ``YYYY-MM-DD`` or None."""
    if value is None:
        return None
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        parsed = value
    else:
        text = str(value).strip()
        if not text:
            return None
        parsed = None
        for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
            try:
                parsed = datetime.strptime(text, fmt).date()
                break
            except ValueError:
                continue
        if parsed is None:
            raise CrmValidationError("Birthday must be a real date in YYYY-MM-DD format.")
    today = today or date.today()
    if parsed > today:
        raise CrmValidationError("Birthday cannot be in the future.")
    if parsed.year < 1900:
        raise CrmValidationError("Birthday year must be 1900 or later.")
    return parsed.isoformat()


def validate_customer_fields(
    data: Mapping[str, Any],
    *,
    today: date | None = None,
    require_consent: bool = True,
) -> dict[str, Any]:
    """Validate and normalise public customer capture fields."""
    name = normalize_name(data.get("name"))
    phone = normalize_phone(data.get("phone"))
    email = normalize_email(data.get("email"))
    birthday = parse_birthday(data.get("birthday"), today=today)
    consent = bool(data.get("consent"))
    if require_consent and not consent:
        raise CrmValidationError(
            "Consent is required to join the customer list and receive the offer."
        )
    return {
        "name": name,
        "phone": phone,
        "phone_normalized": phone,
        "email": email,
        "birthday": birthday,
        "consent": consent,
    }


def validate_offer(percent: Any, label: Any = None) -> dict[str, Any]:
    """Validate the configurable one-time discount offer."""
    try:
        value = float(percent)
    except (TypeError, ValueError) as exc:
        raise CrmValidationError("Discount percent must be a number.") from exc
    if value <= 0 or value > 100:
        raise CrmValidationError("Discount percent must be greater than 0 and at most 100.")
    text = str(label or "").strip()
    if not text:
        text = f"{value:g}% off your next meal"
    if len(text) > 120:
        raise CrmValidationError("Offer label must be 120 characters or fewer.")
    return {"percent": value, "label": text}


def normalize_tags(value: Any) -> list[str]:
    """Accept a comma-separated string or iterable; return unique tags."""
    if value is None:
        return []
    if isinstance(value, str):
        parts: Iterable[Any] = value.split(",")
    elif isinstance(value, (list, tuple, set)):
        parts = value
    else:
        parts = [value]
    tags: list[str] = []
    seen: set[str] = set()
    for part in parts:
        tag = " ".join(str(part).strip().split())
        if not tag:
            continue
        tag = tag[:40]
        key = tag.casefold()
        if key in seen:
            continue
        seen.add(key)
        tags.append(tag)
    return tags


def tags_to_json(value: Any) -> str:
    return json.dumps(normalize_tags(value), ensure_ascii=False)


def tags_from_json(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return normalize_tags(value)
    text = str(value).strip()
    if not text:
        return []
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        return normalize_tags(text)
    if isinstance(parsed, list):
        return normalize_tags(parsed)
    return normalize_tags(text)


def normalize_notes(value: Any) -> str:
    return str(value or "").strip()[:2000]


# ---- Codes, URLs, QR -----------------------------------------------------

def slugify(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "restaurant"


def generate_discount_code(restaurant_slug: str = "", length: int = 6) -> str:
    prefix = re.sub(r"[^A-Za-z0-9]", "", str(restaurant_slug or "SW")).upper()[:3] or "SW"
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    token = "".join(secrets.choice(alphabet) for _ in range(max(4, int(length))))
    return f"{prefix}-{token}"


def join_url(base_url: str, restaurant_slug: str) -> str:
    base = str(base_url or "").strip().rstrip("/")
    slug = slugify(restaurant_slug)
    return f"{base}/?join={quote(slug, safe='')}"


def build_qr_svg(data: str) -> str:
    """Return an inline SVG QR code for ``data`` using bundled ReportLab."""
    from reportlab.graphics import renderSVG, shapes
    from reportlab.graphics.barcode import qr

    widget = qr.QrCodeWidget(str(data))
    widget.barBorder = 4
    margin = 8.0
    width = float(widget.barWidth) + 2 * margin
    height = float(widget.barHeight) + 2 * margin
    drawing = shapes.Drawing(width, height)
    widget.x = margin
    widget.y = margin
    drawing.add(widget)
    return renderSVG.drawToString(drawing)


# ---- Birthday and segment helpers ---------------------------------------

def _as_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def birthday_in_year(birthday: date, year: int) -> date:
    """Return the birthday in ``year``; 29 Feb becomes 28 Feb in common years."""
    day = birthday.day
    last = calendar.monthrange(year, birthday.month)[1]
    return date(year, birthday.month, min(day, last))


def next_birthday(birthday: Any, *, today: date | None = None) -> date | None:
    born = _as_date(birthday)
    if born is None:
        return None
    today = today or date.today()
    candidate = birthday_in_year(born, today.year)
    if candidate < today:
        candidate = birthday_in_year(born, today.year + 1)
    return candidate


def upcoming_birthdays(
    customers: Iterable[Mapping[str, Any]],
    *,
    today: date | None = None,
    days: int = 30,
) -> list[dict[str, Any]]:
    """Customers whose next birthday falls within ``days`` (inclusive)."""
    today = today or date.today()
    rows: list[dict[str, Any]] = []
    for customer in customers:
        nxt = next_birthday(customer.get("birthday"), today=today)
        if nxt is None:
            continue
        delta = (nxt - today).days
        if 0 <= delta <= int(days):
            row = dict(customer)
            row["next_birthday"] = nxt.isoformat()
            row["days_until"] = delta
            rows.append(row)
    rows.sort(key=lambda row: (row["days_until"], str(row.get("name") or "").casefold()))
    return rows


def birthday_this_month(
    customers: Iterable[Mapping[str, Any]], *, today: date | None = None
) -> list[dict[str, Any]]:
    today = today or date.today()
    rows: list[dict[str, Any]] = []
    for customer in customers:
        born = _as_date(customer.get("birthday"))
        if born is not None and born.month == today.month:
            rows.append(dict(customer))
    rows.sort(key=lambda row: (_as_date(row["birthday"]).day, str(row.get("name") or "").casefold()))
    return rows


def segment_definitions() -> list[tuple[str, str]]:
    """Built-in automatic segment keys and labels."""
    return [
        ("all", "All customers"),
        ("birthday_month", "Birthday this month"),
        ("birthday_upcoming", "Upcoming birthdays (30 days)"),
        ("new_30d", "New in last 30 days"),
        ("consented", "Marketing consented"),
        ("missing_birthday", "No birthday on file"),
    ]


def segment_options(customers: Iterable[Mapping[str, Any]]) -> list[tuple[str, str]]:
    """Built-in segments plus one dynamic group per tag currently in use."""
    options = segment_definitions()
    seen: set[str] = set()
    tags: list[str] = []
    for customer in customers:
        for tag in normalize_tags(customer.get("tags")):
            key = tag.casefold()
            if key not in seen:
                seen.add(key)
                tags.append(tag)
    options.extend((f"tag:{tag.casefold()}", f"Tag · {tag}") for tag in sorted(tags, key=str.casefold))
    return options


def _created_date(customer: Mapping[str, Any]) -> date | None:
    raw = customer.get("created_at")
    if not raw:
        return None
    try:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00")).date()
    except ValueError:
        return _as_date(raw)


def segment_customers(
    customers: Iterable[Mapping[str, Any]],
    key: str,
    *,
    today: date | None = None,
    days: int = 30,
) -> list[dict[str, Any]]:
    """Return customers belonging to a built-in or tag-based segment."""
    today = today or date.today()
    people = [dict(customer) for customer in customers]
    if key == "all":
        return people
    if key == "birthday_month":
        return birthday_this_month(people, today=today)
    if key == "birthday_upcoming":
        return upcoming_birthdays(people, today=today, days=days)
    if key == "new_30d":
        cutoff = today - timedelta(days=29)
        return [
            person for person in people
            if (created := _created_date(person)) is not None and cutoff <= created <= today
        ]
    if key == "consented":
        return [person for person in people if bool(person.get("consent"))]
    if key == "missing_birthday":
        return [person for person in people if not str(person.get("birthday") or "").strip()]
    if key.startswith("tag:"):
        wanted = key.split(":", 1)[1].strip().casefold()
        return [
            person for person in people
            if any(tag.casefold() == wanted for tag in normalize_tags(person.get("tags")))
        ]
    return []


# ---- Templates and CSV ---------------------------------------------------

def render_message(
    template_key: str,
    *,
    restaurant_name: str,
    customer_name: str = "there",
    offer_label: str = DEFAULT_OFFER_LABEL,
    discount_code: str = "",
) -> str:
    """Render a deterministic, copyable customer message."""
    template = MESSAGE_TEMPLATES.get(template_key)
    if template is None:
        raise CrmValidationError(f"Unknown message template: {template_key}")
    code = str(discount_code or "").strip()
    code_line = f" Your code is {code}." if code else ""
    return template["template"].format(
        name=str(customer_name or "there").strip() or "there",
        restaurant=str(restaurant_name or "our restaurant").strip() or "our restaurant",
        offer=str(offer_label or DEFAULT_OFFER_LABEL).strip() or DEFAULT_OFFER_LABEL,
        code_line=code_line,
    )


def export_customers_csv(
    customers: Iterable[Mapping[str, Any]],
    *,
    restaurant_slug: str = "customers",
) -> dict[str, Any]:
    """Build a consented-only customer CSV and report every exclusion.

    Customers without marketing consent are never exported. The returned
    ``excluded`` count makes the exclusion explicit instead of silent.
    """
    people = [dict(customer) for customer in customers]
    consented = [customer for customer in people if bool(customer.get("consent"))]
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(CUSTOMER_CSV_COLUMNS), extrasaction="ignore")
    writer.writeheader()
    for customer in consented:
        tags = normalize_tags(customer.get("tags"))
        writer.writerow({
            "customer_id": customer.get("id", ""),
            "name": customer.get("name", ""),
            "phone": customer.get("phone", ""),
            "email": customer.get("email", ""),
            "birthday": customer.get("birthday") or "",
            "consent": "yes",
            "notes": customer.get("notes") or "",
            "tags": "; ".join(tags),
            "joined_at": customer.get("created_at") or "",
            "discount_code": customer.get("discount_code") or "",
            "discount_label": customer.get("discount_label") or "",
            "discount_status": customer.get("discount_status") or "",
            "discount_redeemed_at": customer.get("discount_redeemed_at") or "",
        })
    filename = f"sandwich_{slugify(restaurant_slug)}_customers.csv"
    return {
        "bytes": buffer.getvalue().encode("utf-8-sig"),
        "exported": len(consented),
        "excluded": len(people) - len(consented),
        "filename": filename,
    }


# ---- Batch outreach ------------------------------------------------------

OUTREACH_CHANNELS: dict[str, str] = {
    "whatsapp": "WhatsApp",
    "sms": "SMS",
    "email": "Email",
}

OUTREACH_CSV_COLUMNS: tuple[str, ...] = (
    "customer_id",
    "name",
    "phone",
    "email",
    "channel",
    "subject",
    "message",
    "whatsapp_url",
    "mailto_url",
)


def message_subject(template_key: str, restaurant_name: str) -> str:
    """Return a short email subject for a message template."""
    if template_key not in MESSAGE_TEMPLATES:
        raise CrmValidationError(f"Unknown message template: {template_key}")
    restaurant = str(restaurant_name or "our restaurant").strip() or "our restaurant"
    subjects = {
        "welcome": f"Welcome to {restaurant}",
        "birthday": f"Happy birthday from {restaurant}",
        "win_back": f"We miss you at {restaurant}",
    }
    return subjects.get(template_key, f"Message from {restaurant}")


def whatsapp_chat_url(phone: str, message: str) -> str:
    """Return a wa.me click-to-chat URL for a normalised phone number."""
    digits = re.sub(r"\D", "", str(phone or ""))
    if not digits:
        return ""
    return f"https://wa.me/{digits}?text={quote(str(message or ''), safe='')}"


def mailto_url(email: str, subject: str, body: str) -> str:
    """Return a mailto: URL pre-filled with subject and body."""
    address = str(email or "").strip()
    if not address:
        return ""
    query = urlencode({"subject": str(subject or ""), "body": str(body or "")}, quote_via=quote)
    return f"mailto:{quote(address, safe='@._+-')}?{query}"


def build_outreach(
    customers: Iterable[Mapping[str, Any]],
    template_key: str,
    *,
    restaurant_name: str,
    offer_label: str = DEFAULT_OFFER_LABEL,
) -> dict[str, Any]:
    """Build consent-filtered personalised outreach recipients.

    Every caller gets the same deterministic rules: customers without consent
    are counted and excluded; redeemed codes are omitted from messages. The
    ``missing_contact`` counts are per channel and shown to the owner before
    any send is attempted.
    """
    if template_key not in MESSAGE_TEMPLATES:
        raise CrmValidationError(f"Unknown message template: {template_key}")
    people = [dict(customer) for customer in customers]
    consented = [customer for customer in people if bool(customer.get("consent"))]
    recipients: list[dict[str, Any]] = []
    for customer in consented:
        code = customer.get("discount_code") or ""
        status = customer.get("discount_status") or ""
        subject = message_subject(template_key, restaurant_name)
        message = render_message(
            template_key,
            restaurant_name=restaurant_name,
            customer_name=customer.get("name") or "there",
            offer_label=customer.get("discount_label") or offer_label,
            discount_code="" if status == "redeemed" else code,
        )
        phone = customer.get("phone") or ""
        email = customer.get("email") or ""
        recipients.append({
            "customer_id": customer.get("id"),
            "name": customer.get("name") or "",
            "phone": phone,
            "email": email,
            "consent": True,
            "discount_code": code,
            "discount_status": status,
            "subject": subject,
            "message": message,
            "whatsapp_url": whatsapp_chat_url(phone, message),
            "mailto_url": mailto_url(email, subject, message),
        })
    missing_contact = {
        "whatsapp": sum(1 for row in recipients if not row["phone"]),
        "sms": sum(1 for row in recipients if not row["phone"]),
        "email": sum(1 for row in recipients if not row["email"]),
    }
    return {
        "recipients": recipients,
        "eligible": len(people),
        "consented": len(consented),
        "excluded_no_consent": len(people) - len(consented),
        "missing_contact": missing_contact,
        "template_key": template_key,
        "template_label": MESSAGE_TEMPLATES[template_key]["label"],
    }


def build_outreach_csv(
    recipients: Iterable[Mapping[str, Any]],
    *,
    channel: str = "whatsapp",
    restaurant_slug: str = "customers",
) -> dict[str, Any]:
    """Return a UTF-8 BOM batch CSV for manual/fallback sending."""
    rows = [dict(recipient) for recipient in recipients]
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(OUTREACH_CSV_COLUMNS), extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({
            "customer_id": row.get("customer_id", ""),
            "name": row.get("name", ""),
            "phone": row.get("phone", ""),
            "email": row.get("email", ""),
            "channel": channel,
            "subject": row.get("subject", ""),
            "message": row.get("message", ""),
            "whatsapp_url": row.get("whatsapp_url", ""),
            "mailto_url": row.get("mailto_url", ""),
        })
    filename = f"sandwich_{slugify(restaurant_slug)}_{slugify(channel)}_outreach.csv"
    return {
        "bytes": buffer.getvalue().encode("utf-8-sig"),
        "rows": len(rows),
        "filename": filename,
    }
