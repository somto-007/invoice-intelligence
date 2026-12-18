import os
import unittest
from unittest import mock

from src.invoice_intelligence.explainer import explain, rule_based_explanation

RESULT = {"matched": False, "po_total": "800000", "invoice_total": "850000", "difference": "50000",
          "discrepancies": [{"kind": "AMOUNT_MISMATCH", "item": "Office desks", "expected": "300000",
                             "actual": "350000", "difference": "50000"}]}


class FakeResp:
    def __init__(self, ok=True): self.ok = ok
    def raise_for_status(self):
        if not self.ok: raise RuntimeError("boom")
    def json(self): return {"content": [{"type": "text", "text": "Desks were overcharged."}]}


class FakeClient:
    def __init__(self, ok=True): self.ok, self.calls = ok, []
    def post(self, *a, **k):
        self.calls.append(k)
        return FakeResp(self.ok)


class ExplainerTests(unittest.TestCase):
    def test_rule_based_mentions_item_and_amounts(self):
        text = rule_based_explanation(RESULT)
        self.assertIn("Office desks", text)
        self.assertIn("₦50,000.00", text)

    def test_no_key_uses_rules(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(explain(RESULT, "Acme", "1")[1], "rules")

    def test_matched_never_calls_llm(self):
        client = FakeClient()
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}):
            _, src = explain({"matched": True, "po_total": "1", "invoice_total": "1"}, "A", "1", client)
        self.assertEqual((src, client.calls), ("rules", []))

    def test_llm_used_when_key_present(self):
        client = FakeClient()
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}):
            text, src = explain(RESULT, "Acme", "1", client)
        self.assertEqual((text, src), ("Desks were overcharged.", "llm"))
        self.assertEqual(len(client.calls), 1)

    def test_llm_failure_falls_back(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}):
            _, src = explain(RESULT, "Acme", "1", FakeClient(ok=False))
        self.assertEqual(src, "rules")


if __name__ == "__main__":
    unittest.main()
