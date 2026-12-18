"""Plain-English explanations of comparison results.

If ANTHROPIC_API_KEY is set, an LLM writes the explanation from the findings.
Otherwise (or if the call fails) a rule-based explanation is used, so the app always works.
The LLM is only given the findings computed by comparator.py. It does no arithmetic.
"""
import os

import httpx

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = (
    "You help accounts-payable staff review supplier invoices. You are given discrepancies "
    "already calculated by software. Explain them in plain English in under 120 words, suggest "
    "what a human reviewer should check, and never recalculate or change any figure."
)


def _naira(value: str) -> str:
    n = float(value)
    return f"{'-' if n < 0 else ''}₦{abs(n):,.2f}"


def rule_based_explanation(result: dict) -> str:
    if result["matched"]:
        return f"The invoice matches the purchase order. Total: {_naira(result['po_total'])}."
    lines = [f"Invoice total {_naira(result['invoice_total'])} vs purchase order "
             f"{_naira(result['po_total'])} (difference {_naira(result['difference'])})."]
    for d in result["discrepancies"]:
        kind, item, diff = d["kind"], d["item"], _naira(d["difference"])
        if kind == "AMOUNT_MISMATCH":
            lines.append(f"- '{item}' was billed {_naira(d['actual'])} but the order says {_naira(d['expected'])} ({diff}).")
        elif kind == "MISSING_FROM_INVOICE":
            lines.append(f"- '{item}' ({_naira(d['expected'])}) is on the order but not on the invoice.")
        elif kind == "UNEXPECTED_ITEM":
            lines.append(f"- '{item}' ({_naira(d['actual'])}) is on the invoice but not on the order.")
        elif kind == "DUPLICATE_ITEM":
            lines.append(f"- '{item}' appears more than once on the invoice; check for double billing.")
        elif kind == "TOTAL_MISMATCH":
            lines.append(f"- The invoice's stated total is {_naira(d['actual'])} but its lines add up to {_naira(d['expected'])}.")
    lines.append("Human review is required before payment.")
    return "\n".join(lines)


def explain(result: dict, supplier: str, invoice_number: str, client=None) -> tuple[str, str]:
    """Return (explanation, source) where source is 'llm' or 'rules'."""
    if result["matched"]:
        return rule_based_explanation(result), "rules"
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return rule_based_explanation(result), "rules"
    prompt = (f"Supplier: {supplier}\nInvoice: {invoice_number}\nFindings (currency NGN):\n"
              + rule_based_explanation(result))
    try:
        resp = (client or httpx).post(
            API_URL,
            headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": os.environ.get("ANTHROPIC_MODEL", DEFAULT_MODEL), "max_tokens": 400,
                  "system": SYSTEM_PROMPT, "messages": [{"role": "user", "content": prompt}]},
            timeout=20.0)
        resp.raise_for_status()
        text = "".join(b.get("text", "") for b in resp.json()["content"] if b.get("type") == "text").strip()
        if text:
            return text, "llm"
    except Exception:
        pass
    return rule_based_explanation(result), "rules"
