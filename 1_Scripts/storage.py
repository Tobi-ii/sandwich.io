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
