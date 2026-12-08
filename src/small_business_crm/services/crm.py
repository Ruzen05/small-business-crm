"""CRM service layer for seeding demo accounts and exporting customer CSVs."""

from __future__ import annotations

import csv
from datetime import UTC, datetime, timedelta
from pathlib import Path

from small_business_crm.config import CrmConfig
from small_business_crm.models import Customer, CustomerNote, FollowUp, Order
from small_business_crm.services.storage import CrmStorage


def create_storage(config: CrmConfig | None = None) -> CrmStorage:
    """Instantiate configured CrmStorage."""
    cfg = config or CrmConfig.from_env()
    return CrmStorage(db_path=cfg.db_path, vip_threshold=cfg.vip_threshold)


def seed_demo_data(storage: CrmStorage) -> dict[str, int]:
    """Populate realistic small-business customers, orders, follow-ups, & notes."""
    if storage.list_customers():
        return {"customers": len(storage.list_customers())}

    today = datetime.now(UTC).date()
    c1 = storage.create_customer(
        Customer(
            name="Maya Patel",
            email="maya@artisancafe.io",
            phone="+1-555-0142",
            company="Artisan Cafe LLC",
            tags=["wholesale", "espresso"],
        )
    )
    c2 = storage.create_customer(
        Customer(
            name="Liam O'Connor",
            email="liam@oakwoodbakery.com",
            phone="+1-555-0198",
            company="Oakwood Bakery",
            tags=["retail"],
        )
    )
    c3 = storage.create_customer(
        Customer(
            name="Sofia Chen",
            email="sofia@bloomstudio.co",
            company="Bloom Studio",
            tags=["prospect"],
        )
    )
    assert c1.id and c2.id and c3.id

    storage.create_order(
        Order(
            customer_id=c1.id,
            order_number="ORD-1001",
            description="40kg Espresso Blend + Syrups",
            amount=1250.0,
            status="fulfilled",
        )
    )
    storage.create_order(
        Order(
            customer_id=c2.id,
            order_number="ORD-1002",
            description="Seasonal Matcha Tin Pack",
            amount=420.0,
            status="paid",
        )
    )

    storage.add_followup(
        FollowUp(
            customer_id=c1.id,
            title="Send Q2 wholesale reorder catalog",
            due_date=today - timedelta(days=2),
            priority="high",
        )
    )
    storage.add_followup(
        FollowUp(
            customer_id=c3.id,
            title="Follow up on sample tasting box quote",
            due_date=today + timedelta(days=3),
            priority="medium",
        )
    )
    storage.add_note(
        CustomerNote(
            customer_id=c1.id,
            channel="call",
            body="Prefers Tuesday morning deliveries before 9am.",
        )
    )
    return {"customers": 3, "orders": 2, "followups": 2, "notes": 1}


def export_customers_csv(storage: CrmStorage, output_path: Path) -> Path:
    """Export all CRM customers and revenue totals to a CSV file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    customers = storage.list_customers()
    with output_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["id", "name", "email", "company", "stage", "order_count", "total_spent"])
        for c in customers:
            writer.writerow(
                [c.id, c.name, c.email, c.company, c.stage, c.order_count, f"{c.total_spent:.2f}"]
            )
    return output_path
