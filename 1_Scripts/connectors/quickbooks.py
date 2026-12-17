"""QuickBooks POS connector.

Wraps the reference flattener in 0_Inputs/flatten_pos_sales.py without editing it.
"""

from __future__ import annotations

import importlib.util
import os
import sys
import pandas as pd

from .base import BaseConnector

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_FLATTENER = os.path.join(_ROOT, "0_Inputs", "flatten_pos_sales.py")


class QuickBooksConnector(BaseConnector):
    name = "quickbooks"
    label = "QuickBooks POS"

    def required_raw_columns(self) -> list[str]:
        # The flattener expects the raw QuickBooks export; we delegate detection
        # to it. We only require that the flattened output has the 16 columns.
        return []

    def flatten(self, raw_path: str) -> pd.DataFrame:
        spec = importlib.util.spec_from_file_location("flatten_pos_sales", _FLATTENER)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        # The reference module exposes a flatten function if present; otherwise
        # fall back to reading the already-flattened CSV.
        if hasattr(mod, "flatten"):
            return mod.flatten(raw_path)
        # Fallback: assume the file is already in canonical 16-column form.
        return pd.read_csv(raw_path)