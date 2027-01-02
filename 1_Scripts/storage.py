"""Storage contract for Phase 0 (PRD FR-10).

The app talks to this interface only. Phase 0 ships a local SQLite adapter
(`sqlite_store.py`); a future Supabase adapter can implement the same methods
without touching metrics, expenses or the UI.

Every business row is namespaced by `restaurant_id` from day one so tenancy is
a later migration rather than a rewrite.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Any, Iterable

import pandas as pd

DEFAULT_RESTAURANT_ID = "rest_001"
DEFAULT_RESTAURANT_NAME = "Demo Restaurant"


class Storage(ABC):
    """Persistence boundary used by the Streamlit app and tests."""

    @abstractmethod
    def get_cost_map(self) -> dict[str, float]:
        """Return saved non-blank unit costs keyed by item_name."""

    @abstractmethod
    def list_costs(self) -> pd.DataFrame:
        """Return one row per menu item with item_name, metadata, unit_cost, note."""

    @abstractmethod
    def ensure_menu_items(self, items: pd.DataFrame | Iterable[dict[str, Any]]) -> int:
        """Register item metadata without overwriting saved costs."""

    @abstractmethod
    def set_cost(
        self,
        item_name: str,
        unit_cost: float | None,
        *,
        source: str = "edit",
        note: str | None = None,
    ) -> dict[str, Any]:
        """Update one item's unit cost and append an edit-history row."""

    @abstractmethod
    def set_costs(
        self,
        updates: dict[str, float | None],
        *,
        source: str = "edit",
    ) -> list[dict[str, Any]]:
        """Update several unit costs atomically; return the changed rows."""

    @abstractmethod
    def cost_history(self, item_name: str | None = None) -> list[dict[str, Any]]:
        """Return edit history, optionally filtered to one item."""

    @abstractmethod
    def seed_expenses(self, expenses_df: pd.DataFrame | None) -> int:
        """Seed the expense ledger only when it is empty; return rows inserted."""

    @abstractmethod
    def list_expenses(self) -> pd.DataFrame:
        """Return the owner's expense ledger with stable ids."""

    @abstractmethod
    def add_expense(
        self,
        expense_date: date | pd.Timestamp | str,
        category: str,
        detail: str,
        amount: float,
        spread: str = "day",
        note: str = "",
    ) -> int:
        """Insert one expense and return its stable id."""

    @abstractmethod
    def update_expense(self, expense_id: int, **fields: Any) -> dict[str, Any]:
        """Edit an expense, record history and return the updated row."""

    @abstractmethod
    def delete_expense(self, expense_id: int) -> bool:
        """Delete an expense and record history; return False if it did not exist."""

    @abstractmethod
    def expense_history(self) -> list[dict[str, Any]]:
        """Return the expense audit trail."""

    @abstractmethod
    def record_upload(
        self,
        name: str,
        sha256: str,
        period_start: date | pd.Timestamp | str | None,
        period_end: date | pd.Timestamp | str | None,
    ) -> int:
        """Store upload metadata, marking an earlier active same-period upload superseded."""

    @abstractmethod
    def replace_transactions(self, sales_df: pd.DataFrame, *, upload_id: int | None = None) -> int:
        """Replace stored sales transaction lines for this restaurant (current dataset)."""

    @abstractmethod
    def list_receipt_summaries(self, limit: int = 500) -> list[dict[str, Any]]:
        """Return recent receipt summaries from stored sales transactions."""

    # ---- Customer CRM (new product layer; every row scoped by restaurant_id) ----

    @abstractmethod
    def get_restaurant(self) -> dict[str, Any]:
        """Return the current restaurant profile (id, name, slug)."""

    @abstractmethod
    def get_restaurant_by_slug(self, slug: str) -> dict[str, Any] | None:
        """Return a restaurant profile matching a public QR slug, if any."""

    @abstractmethod
    def list_customers(
        self,
        search: str = "",
        tag: str | None = None,
        consent_only: bool = False,
    ) -> list[dict[str, Any]]:
        """Return this restaurant's customers with their latest discount code."""

    @abstractmethod
    def get_customer(self, customer_id: int) -> dict[str, Any] | None:
        """Return one customer scoped to this restaurant, or None."""

    @abstractmethod
    def register_customer(
        self,
        *,
        name: str,
        phone: str,
        email: str,
        birthday: str | date | None = None,
        consent: bool = True,
        duplicate_action: str = "error",
        today: date | None = None,
    ) -> dict[str, Any]:
        """Create a customer + one-time discount, or explicitly update a duplicate."""

    @abstractmethod
    def update_customer_notes_tags(
        self,
        customer_id: int,
        *,
        notes: str | None = None,
        tags: Iterable[str] | str | None = None,
    ) -> dict[str, Any]:
        """Update internal notes/tags and append an edit-history row."""

    @abstractmethod
    def set_customer_consent(self, customer_id: int, consent: bool) -> dict[str, Any]:
        """Record marketing consent or withdrawal and append audit history."""

    @abstractmethod
    def get_discount_offer(self) -> dict[str, Any]:
        """Return the restaurant's configurable one-time discount offer."""

    @abstractmethod
    def get_message_sender_settings(self) -> dict[str, str]:
        """Return per-restaurant sender identity settings for outreach."""

    @abstractmethod
    def set_message_sender_settings(
        self,
        *,
        sender_name: str = "",
        email_from: str = "",
        reply_to: str = "",
        sms_from: str = "",
        whatsapp_from: str = "",
    ) -> dict[str, str]:
        """Persist per-restaurant sender identity settings for outreach."""

    @abstractmethod
    def set_discount_offer(self, percent: float, label: str | None = None) -> dict[str, Any]:
        """Configure the one-time offer used by future registrations."""

    @abstractmethod
    def list_discount_codes(self, customer_id: int | None = None) -> list[dict[str, Any]]:
        """Return issued/redeemed discount codes for this restaurant."""

    @abstractmethod
    def redeem_discount(self, code: str, redeemed_by: str = "") -> dict[str, Any]:
        """Mark an issued discount code redeemed exactly once."""

    @abstractmethod
    def customer_history(self, customer_id: int | None = None) -> list[dict[str, Any]]:
        """Return the CRM audit trail for this restaurant."""

    @abstractmethod
    def log_message(
        self,
        customer_id: int | None,
        channel: str,
        template_key: str,
        recipient: str,
        status: str,
        *,
        provider_id: str = "",
        error: str = "",
    ) -> dict[str, Any]:
        """Record an outreach send/failure/skip attempt for this restaurant."""

    @abstractmethod
    def list_message_log(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return recent outreach attempts for this restaurant, newest first."""

    @abstractmethod
    def list_transaction_attributions(
        self,
        *,
        status: str | None = None,
        customer_id: int | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Return receipt-to-customer attribution links for this restaurant."""

    @abstractmethod
    def get_transaction_attribution_for_receipt(self, receipt_key: str) -> dict[str, Any] | None:
        """Return the active attribution for a receipt key, if any."""

    @abstractmethod
    def match_transaction(
        self,
        *,
        customer_id: int,
        receipt_key: str,
        receipt_no: str | None = None,
        sale_date: str | date | None = None,
        receipt_total: float | None = None,
        method: str = "manual",
        attributed_by: str = "",
        note: str = "",
    ) -> dict[str, Any]:
        """Link a receipt to a customer (one active match per receipt)."""

    @abstractmethod
    def unmatch_transaction(self, attribution_id: int, *, note: str = "") -> dict[str, Any]:
        """Reverse an attribution link without deleting the audit record."""
