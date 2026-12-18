# Invoice Intelligence

Compares a supplier invoice against its purchase order, flags discrepancies, explains them in plain English, stores the review, and lets a human approve or reject it.

**Design rule:** Python does all the money maths (`Decimal`, never floats). The AI model only explains findings that Python already calculated, so it can't invent numbers. If no API key is set, or the AI call fails, a rule-based explanation is used instead, so the app always works.

## Example

| Item | Purchase order | Invoice |
|---|---|---|
| Office chairs | ₦500,000 | ₦500,000 |
| Office desks | ₦300,000 | ₦350,000 |
| **Total** | **₦800,000** | **₦850,000** |

Result: one `AMOUNT_MISMATCH` on *Office desks*, difference ₦50,000, status `pending` until a human decides.

## Structure

```
src/invoice_intelligence/
  comparator.py   pure comparison logic (Decimal), no I/O
  database.py     SQLite storage (parameterised queries)
  explainer.py    LLM explanation with rule-based fallback
  api.py          FastAPI endpoints
main.py           app entry point
tests/            unittest suite (27 tests)
```

Discrepancy types: `AMOUNT_MISMATCH`, `MISSING_FROM_INVOICE`, `UNEXPECTED_ITEM`, `DUPLICATE_ITEM`, `TOTAL_MISMATCH`.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Open http://127.0.0.1:8000/docs for the interactive API.

Optional AI explanations:

```bash
export ANTHROPIC_API_KEY=your-key      # never commit this
```

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | health check |
| POST | `/reviews` | submit PO + invoice, get findings and explanation |
| GET | `/reviews?status=pending` | list reviews |
| GET | `/reviews/{id}` | one review |
| POST | `/reviews/{id}/decision` | `{"decision": "approved" \| "rejected", "note": "..."}` (once only) |

```bash
curl -X POST localhost:8000/reviews -H 'content-type: application/json' -d '{
  "supplier": "Acme Furniture", "invoice_number": "INV-001", "po_number": "PO-001",
  "po_items": [{"description": "Office chairs", "amount": "500000"}, {"description": "Office desks", "amount": "300000"}],
  "invoice_items": [{"description": "Office chairs", "amount": "500000"}, {"description": "Office desks", "amount": "350000"}]
}'
```

## Tests

```bash
python -m unittest discover -s tests -t . -v
```

## Deploy

**Render (free tier):** push to GitHub, then Render → New → Blueprint → select the repo (uses `render.yaml`). Add `ANTHROPIC_API_KEY` in the dashboard if you want AI explanations. The free tier's filesystem is ephemeral, so reviews reset on redeploy; attach a disk or move to Postgres for persistence.

**Docker:** `docker build -t invoice-intelligence . && docker run -p 8000:8000 -v invoice-data:/data invoice-intelligence`

## Possible next steps

Quantity and unit-price fields, tolerance thresholds (e.g. ignore differences under ₦100), CSV/PDF invoice upload, authentication, Postgres.
