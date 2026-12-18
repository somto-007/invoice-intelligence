import unittest
from decimal import Decimal as D

from src.invoice_intelligence.comparator import (AMOUNT_MISMATCH, DUPLICATE_ITEM, MISSING_FROM_INVOICE,
                                                 TOTAL_MISMATCH, UNEXPECTED_ITEM, LineItem, compare, to_decimal)

PO = [LineItem("Office chairs", D("500000")), LineItem("Office desks", D("300000"))]


class CompareTests(unittest.TestCase):
    def test_matching_invoice(self):
        r = compare(PO, list(PO))
        self.assertTrue(r.matched)
        self.assertEqual(r.difference, D("0"))

    def test_readme_example_desks_overcharged(self):
        inv = [LineItem("Office chairs", D("500000")), LineItem("Office desks", D("350000"))]
        r = compare(PO, inv)
        self.assertFalse(r.matched)
        self.assertEqual(r.po_total, D("800000"))
        self.assertEqual(r.invoice_total, D("850000"))
        self.assertEqual(r.difference, D("50000"))
        d = r.discrepancies[0]
        self.assertEqual((d.kind, d.item, d.difference), (AMOUNT_MISMATCH, "Office desks", D("50000")))

    def test_missing_item(self):
        r = compare(PO, [PO[0]])
        self.assertEqual(r.discrepancies[0].kind, MISSING_FROM_INVOICE)
        self.assertEqual(r.difference, D("-300000"))

    def test_unexpected_item(self):
        r = compare(PO, PO + [LineItem("Delivery", D("20000"))])
        self.assertEqual(r.discrepancies[0].kind, UNEXPECTED_ITEM)

    def test_names_match_ignoring_case_and_spacing(self):
        inv = [LineItem("  OFFICE   chairs ", D("500000")), LineItem("office desks", D("300000"))]
        self.assertTrue(compare(PO, inv).matched)

    def test_duplicate_item_flagged(self):
        inv = PO + [LineItem("Office desks", D("300000"))]
        kinds = {d.kind for d in compare(PO, inv).discrepancies}
        self.assertIn(DUPLICATE_ITEM, kinds)
        self.assertIn(AMOUNT_MISMATCH, kinds)

    def test_stated_total_mismatch(self):
        r = compare(PO, list(PO), invoice_stated_total=D("810000"))
        self.assertEqual(r.discrepancies[0].kind, TOTAL_MISMATCH)
        self.assertEqual(r.discrepancies[0].difference, D("10000"))

    def test_no_float_rounding_errors(self):
        po = [LineItem("a", D("0.10")), LineItem("b", D("0.20"))]
        inv = [LineItem("a", D("0.10")), LineItem("b", D("0.20"))]
        self.assertEqual(compare(po, inv).invoice_total, D("0.30"))

    def test_empty_description_rejected(self):
        with self.assertRaises(ValueError):
            compare(PO, [LineItem("  ", D("1"))])


class ToDecimalTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(to_decimal("12.50"), D("12.50"))

    def test_invalid(self):
        for bad in ("abc", "-5", "NaN", "Infinity"):
            with self.assertRaises(ValueError):
                to_decimal(bad)


if __name__ == "__main__":
    unittest.main()
