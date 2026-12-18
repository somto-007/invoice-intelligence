import unittest

from src.invoice_intelligence.database import Database


def make(db):
    return db.add_review(supplier="Acme", invoice_number="INV-1", po_number="PO-1", po=[], invoice=[],
                         result={"matched": False}, explanation="x", explanation_source="rules")


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")

    def test_add_and_get(self):
        rid = make(self.db)
        r = self.db.get_review(rid)
        self.assertEqual((r["supplier"], r["status"]), ("Acme", "pending"))
        self.assertEqual(r["result"], {"matched": False})

    def test_missing_review(self):
        self.assertIsNone(self.db.get_review(99))

    def test_decision_recorded_once(self):
        rid = make(self.db)
        self.assertTrue(self.db.record_decision(rid, "approved", "ok"))
        self.assertFalse(self.db.record_decision(rid, "rejected", "changed mind"))
        self.assertEqual(self.db.get_review(rid)["status"], "approved")

    def test_invalid_decision(self):
        rid = make(self.db)
        with self.assertRaises(ValueError):
            self.db.record_decision(rid, "maybe", None)

    def test_list_filter(self):
        a, b = make(self.db), make(self.db)
        self.db.record_decision(a, "rejected", None)
        self.assertEqual([r["id"] for r in self.db.list_reviews("pending")], [b])
        self.assertEqual(len(self.db.list_reviews()), 2)

    def test_sql_injection_text_is_stored_literally(self):
        rid = self.db.add_review(supplier="x'); DROP TABLE reviews;--", invoice_number="1", po_number="1",
                                 po=[], invoice=[], result={}, explanation="", explanation_source="rules")
        self.assertEqual(self.db.get_review(rid)["supplier"], "x'); DROP TABLE reviews;--")


if __name__ == "__main__":
    unittest.main()
