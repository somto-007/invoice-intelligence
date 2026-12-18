import os
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from src.invoice_intelligence.api import create_app

BODY = {
    "supplier": "Acme Furniture", "invoice_number": "INV-001", "po_number": "PO-001",
    "po_items": [{"description": "Office chairs", "amount": "500000"},
                 {"description": "Office desks", "amount": "300000"}],
    "invoice_items": [{"description": "Office chairs", "amount": "500000"},
                      {"description": "Office desks", "amount": "350000"}],
}


class ApiTests(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(os.environ, {}, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = TestClient(create_app(":memory:"))

    def test_health(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})

    def test_create_review_flags_discrepancy(self):
        r = self.client.post("/reviews", json=BODY)
        self.assertEqual(r.status_code, 201)
        data = r.json()
        self.assertEqual(data["status"], "pending")
        self.assertFalse(data["result"]["matched"])
        self.assertEqual(data["result"]["difference"], "50000")
        self.assertIn("Office desks", data["explanation"])

    def test_full_flow_with_decision(self):
        rid = self.client.post("/reviews", json=BODY).json()["id"]
        self.assertEqual(len(self.client.get("/reviews?status=pending").json()), 1)
        d = self.client.post(f"/reviews/{rid}/decision", json={"decision": "rejected", "note": "Ask supplier"})
        self.assertEqual(d.json()["status"], "rejected")
        self.assertEqual(self.client.get(f"/reviews/{rid}").json()["decision_note"], "Ask supplier")
        again = self.client.post(f"/reviews/{rid}/decision", json={"decision": "approved"})
        self.assertEqual(again.status_code, 409)

    def test_not_found(self):
        self.assertEqual(self.client.get("/reviews/42").status_code, 404)
        self.assertEqual(self.client.post("/reviews/42/decision", json={"decision": "approved"}).status_code, 404)

    def test_validation_errors(self):
        bad = dict(BODY, invoice_items=[{"description": "x", "amount": "-5"}])
        self.assertEqual(self.client.post("/reviews", json=bad).status_code, 422)
        self.assertEqual(self.client.post("/reviews", json=dict(BODY, po_items=[])).status_code, 422)
        rid = self.client.post("/reviews", json=BODY).json()["id"]
        self.assertEqual(self.client.post(f"/reviews/{rid}/decision", json={"decision": "maybe"}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
