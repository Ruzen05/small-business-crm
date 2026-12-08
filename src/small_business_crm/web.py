"""FastAPI Small Business CRM web interface and REST endpoints."""

from __future__ import annotations

import html
from datetime import date

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from small_business_crm.config import CrmConfig
from small_business_crm.models import Customer, CustomerNote, FollowUp, Order
from small_business_crm.services.crm import create_storage, seed_demo_data


class CustomerCreatePayload(BaseModel):
    """Customer creation payload."""

    name: str
    email: str
    phone: str = ""
    company: str = ""
    tags: list[str] = []


class OrderCreatePayload(BaseModel):
    """Order creation payload."""

    customer_id: int
    order_number: str
    description: str
    amount: float
    status: str = "paid"


class FollowUpPayload(BaseModel):
    """Follow-up task creation payload."""

    customer_id: int
    title: str
    due_date: date
    priority: str = "medium"


class NotePayload(BaseModel):
    """Customer interaction note payload."""

    customer_id: int
    channel: str = "internal"
    body: str


def create_web_app(config: CrmConfig | None = None, seed_demo: bool = False) -> FastAPI:
    """Create the FastAPI Small Business CRM web application."""
    storage = create_storage(config)
    if seed_demo:
        seed_demo_data(storage)
    app = FastAPI(title="Small Business CRM", version="0.1.0")
    app.state.storage = storage

    @app.get("/", response_class=HTMLResponse)
    def dashboard() -> str:
        s = storage.summary()
        customers = storage.list_customers()
        followups = storage.list_followups(pending_only=True)
        c_rows = (
            "".join(
                f"<tr><td>{html.escape(c.name)}</td><td>{html.escape(c.company or '-')}</td>"
                f"<td>{html.escape(c.stage.upper())}</td><td>{c.order_count}</td>"
                f"<td>${c.total_spent:,.2f}</td></tr>"
                for c in customers
            )
            or "<tr><td colspan='5'>No customers yet</td></tr>"
        )
        f_items = (
            "".join(
                f"<li><strong>[{html.escape(f.priority.upper())}]</strong> "
                f"{html.escape(f.title)} (due {f.due_date.isoformat()})</li>"
                for f in followups
            )
            or "<li>No pending follow-ups</li>"
        )

        return (
            "<!doctype html><html><head><meta charset='utf-8'>"
            "<title>Small Business CRM</title>"
            "<style>body{font-family:system-ui,sans-serif;max-width:980px;margin:2rem auto;"
            "padding:0 1rem;background:#0f172a;color:#e2e8f0}.cards{display:grid;"
            "grid-template-columns:repeat(4,1fr);gap:1rem;margin:1rem 0}.card{background:#1e293b;"
            "padding:1rem;border-radius:8px}table{width:100%;border-collapse:collapse}"
            "th,td{border:1px solid #334155;padding:.55rem;text-align:left}th{background:#1e293b}"
            "</style></head><body><h1>Small Business CRM</h1><div class='cards'>"
            f"<div class='card'>Customers<br><strong>{s['total_customers']}</strong></div>"
            f"<div class='card'>Orders<br><strong>{s['total_orders']}</strong></div>"
            f"<div class='card'>Revenue<br><strong>${s['total_revenue']:,.2f}</strong></div>"
            f"<div class='card'>Overdue Follow-Ups<br>"
            f"<strong>{s['overdue_followups']}</strong></div></div>"
            f"<h2>Pending Follow-Ups</h2><ul>{f_items}</ul>"
            "<h2>Customer Directory</h2><table><thead><tr><th>Name</th><th>Company</th>"
            "<th>Stage</th><th>Orders</th><th>LTV</th></tr></thead>"
            f"<tbody>{c_rows}</tbody></table></body></html>"
        )

    @app.get("/api/summary")
    def get_summary() -> dict[str, object]:
        return storage.summary()

    @app.get("/api/customers")
    def list_customers(q: str | None = None, stage: str | None = None) -> dict[str, object]:
        return {
            "customers": [
                c.model_dump(mode="json") for c in storage.list_customers(search=q, stage=stage)
            ]
        }

    @app.post("/api/customers")
    def create_customer(payload: CustomerCreatePayload) -> dict[str, object]:
        created = storage.create_customer(Customer(**payload.model_dump()))
        return created.model_dump(mode="json")

    @app.get("/api/customers/{customer_id}")
    def get_customer_360(customer_id: int) -> dict[str, object]:
        prof = storage.get_profile_360(customer_id)
        if prof is None:
            raise HTTPException(status_code=404, detail="Customer not found")
        return prof.model_dump(mode="json")

    @app.post("/api/orders")
    def create_order(payload: OrderCreatePayload) -> dict[str, object]:
        created = storage.create_order(Order(**payload.model_dump()))  # type: ignore[arg-type]
        return created.model_dump(mode="json")

    @app.post("/api/followups")
    def create_followup(payload: FollowUpPayload) -> dict[str, object]:
        created = storage.add_followup(FollowUp(**payload.model_dump()))  # type: ignore[arg-type]
        return created.model_dump(mode="json")

    @app.post("/api/followups/{followup_id}/complete")
    def complete_followup(followup_id: int) -> dict[str, object]:
        ok = storage.complete_followup(followup_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Follow-up not found")
        return {"completed": followup_id}

    @app.post("/api/notes")
    def create_note(payload: NotePayload) -> dict[str, object]:
        created = storage.add_note(CustomerNote(**payload.model_dump()))  # type: ignore[arg-type]
        return created.model_dump(mode="json")

    return app
