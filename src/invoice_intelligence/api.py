"""FastAPI backend."""
import os
from decimal import Decimal
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

from .comparator import LineItem, compare, to_decimal
from .database import Database
from .explainer import explain


class LineItemIn(BaseModel):
    description: str = Field(min_length=1, max_length=200)
    amount: Decimal

    @field_validator("amount")
    @classmethod
    def valid_amount(cls, v):
        return to_decimal(v)


class ReviewIn(BaseModel):
    supplier: str = Field(min_length=1, max_length=200)
    invoice_number: str = Field(min_length=1, max_length=100)
    po_number: str = Field(min_length=1, max_length=100)
    po_items: list[LineItemIn] = Field(min_length=1)
    invoice_items: list[LineItemIn] = Field(min_length=1)
    invoice_stated_total: Optional[Decimal] = None


class DecisionIn(BaseModel):
    decision: Literal["approved", "rejected"]
    note: Optional[str] = Field(default=None, max_length=1000)


def create_app(db_path: str | None = None) -> FastAPI:
    db = Database(db_path or os.environ.get("INVOICE_DB", "data/invoice_intelligence.db"))
    app = FastAPI(title="Invoice Intelligence", version="1.0.0",
                  description="Compare invoices to purchase orders; Python finds discrepancies, AI explains them.")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/reviews", status_code=201)
    def create_review(body: ReviewIn):
        po = [LineItem(i.description, i.amount) for i in body.po_items]
        inv = [LineItem(i.description, i.amount) for i in body.invoice_items]
        try:
            result = compare(po, inv, body.invoice_stated_total).to_dict()
        except ValueError as e:
            raise HTTPException(422, str(e))
        explanation, source = explain(result, body.supplier, body.invoice_number)
        review_id = db.add_review(
            supplier=body.supplier, invoice_number=body.invoice_number, po_number=body.po_number,
            po=[{"description": i.description, "amount": str(i.amount)} for i in po],
            invoice=[{"description": i.description, "amount": str(i.amount)} for i in inv],
            result=result, explanation=explanation, explanation_source=source)
        return db.get_review(review_id)

    @app.get("/reviews")
    def list_reviews(status: Optional[Literal["pending", "approved", "rejected"]] = None):
        return db.list_reviews(status)

    @app.get("/reviews/{review_id}")
    def get_review(review_id: int):
        review = db.get_review(review_id)
        if not review:
            raise HTTPException(404, "Review not found")
        return review

    @app.post("/reviews/{review_id}/decision")
    def decide(review_id: int, body: DecisionIn):
        review = db.get_review(review_id)
        if not review:
            raise HTTPException(404, "Review not found")
        if not db.record_decision(review_id, body.decision, body.note):
            raise HTTPException(409, "A decision has already been recorded for this review")
        return db.get_review(review_id)

    return app


def app_factory() -> FastAPI:
    return create_app()
