"""Base connector interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
import pandas as pd


class BaseConnector(ABC):
    name: str = ""
    label: str = ""

    @abstractmethod
    def flatten(self, raw_path: str) -> pd.DataFrame:
        """Read a raw export and return a DataFrame with the canonical 16 columns."""

    @abstractmethod
    def required_raw_columns(self) -> list[str]:
        """Columns the raw export must contain."""

    def describe(self) -> str:
        return self.label or self.name