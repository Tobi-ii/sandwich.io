"""Source-system connectors. Each maps a raw export to the canonical 16-column frame."""

from .base import BaseConnector  # noqa: F401
from .quickbooks import QuickBooksConnector  # noqa: F401

REGISTRY = {
    "quickbooks": QuickBooksConnector,
}

__all__ = ["BaseConnector", "QuickBooksConnector", "REGISTRY"]