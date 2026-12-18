"""Deterministic invoice vs purchase-order comparison.

All money maths happens here, in Decimal. The AI layer never calculates anything;
it only explains the findings produced by this module.
"""
from dataclasses import dataclass, asdict
from decimal import Decimal, InvalidOperation
from typing import Iterable

AMOUNT_MISMATCH = "AMOUNT_MISMATCH"
MISSING_FROM_INVOICE = "MISSING_FROM_INVOICE"
UNEXPECTED_ITEM = "UNEXPECTED_ITEM"
DUPLICATE_ITEM = "DUPLICATE_ITEM"
TOTAL_MISMATCH = "TOTAL_MISMATCH"


@dataclass(frozen=True)
class LineItem:
    description: str
    amount: Decimal


@dataclass(frozen=True)
class Discrepancy:
    kind: str
    item: str
    expected: Decimal
    actual: Decimal
    difference: Decimal  # actual - expected

    def to_dict(self) -> dict:
        d = asdict(self)
        for key in ("expected", "actual", "difference"):
            d[key] = str(d[key])
        return d


@dataclass(frozen=True)
class ComparisonResult:
    po_total: Decimal
    invoice_total: Decimal
    difference: Decimal  # invoice - po
    discrepancies: tuple

    @property
    def matched(self) -> bool:
        return not self.discrepancies

    def to_dict(self) -> dict:
        return {
            "matched": self.matched,
            "po_total": str(self.po_total),
            "invoice_total": str(self.invoice_total),
            "difference": str(self.difference),
            "discrepancies": [d.to_dict() for d in self.discrepancies],
        }


def to_decimal(value) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Invalid amount: {value!r}")
    if not amount.is_finite():
        raise ValueError(f"Invalid amount: {value!r}")
    if amount < 0:
        raise ValueError(f"Amount cannot be negative: {value!r}")
    return amount


def normalise(description: str) -> str:
    return " ".join(description.lower().split())


def _group(items: Iterable[LineItem]) -> tuple[dict, dict]:
    """Return (totals by normalised name, occurrence counts)."""
    totals: dict[str, Decimal] = {}
    counts: dict[str, int] = {}
    for item in items:
        key = normalise(item.description)
        if not key:
            raise ValueError("Line item description cannot be empty")
        totals[key] = totals.get(key, Decimal("0")) + item.amount
        counts[key] = counts.get(key, 0) + 1
    return totals, counts


def compare(po_items, invoice_items, invoice_stated_total=None) -> ComparisonResult:
    """Compare invoice line items against purchase order line items."""
    po_items, invoice_items = list(po_items), list(invoice_items)
    po_totals, _ = _group(po_items)
    inv_totals, inv_counts = _group(invoice_items)
    labels = {}
    for item in po_items + invoice_items:
        labels.setdefault(normalise(item.description), item.description.strip())

    found = []
    zero = Decimal("0")
    for key in po_totals:
        if key not in inv_totals:
            found.append(Discrepancy(MISSING_FROM_INVOICE, labels[key], po_totals[key], zero, -po_totals[key]))
        elif inv_totals[key] != po_totals[key]:
            found.append(Discrepancy(AMOUNT_MISMATCH, labels[key], po_totals[key], inv_totals[key],
                                     inv_totals[key] - po_totals[key]))
    for key, amount in inv_totals.items():
        if key not in po_totals:
            found.append(Discrepancy(UNEXPECTED_ITEM, labels[key], zero, amount, amount))
    for key, count in inv_counts.items():
        if count > 1 and key in po_totals:
            found.append(Discrepancy(DUPLICATE_ITEM, labels[key], po_totals[key], inv_totals[key],
                                     inv_totals[key] - po_totals[key]))

    po_total = sum(po_totals.values(), zero)
    invoice_total = sum(inv_totals.values(), zero)
    if invoice_stated_total is not None and invoice_stated_total != invoice_total:
        found.append(Discrepancy(TOTAL_MISMATCH, "Invoice stated total", invoice_total,
                                 invoice_stated_total, invoice_stated_total - invoice_total))
    return ComparisonResult(po_total, invoice_total, invoice_total - po_total, tuple(found))
