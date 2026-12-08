"""Tests for CRM CRUD, LTV/VIP auto-promotion, overdue follow-ups, CSV export, API, & CLI."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from typer.testing import CliRunner

from small_business_crm.cli import app as cli_app
from small_business_crm.config import CrmConfig
from small_business_crm.services.crm import create_storage, export_customers_csv, seed_demo_data
from small_business_crm.web import create_web_app


def test_crm_ltv_vip_promotion_overdue_followups_and_csv(tmp_path: Path) -> None:
    cfg = CrmConfig(db_path=tmp_path / "crm.db", vip_threshold=1000.0)
    storage = create_storage(cfg)
    seed_demo_data(storage)

    customers = storage.list_customers()
    assert len(customers) == 3
    # Maya Patel spent $1250 >= $1000 -> auto-promoted to VIP
    maya = customers[0]
    assert maya.name == "Maya Patel"
    assert maya.stage == "vip"
    assert maya.total_spent == 1250.0

    # Liam spent $420 -> active stage
    liam = next(c for c in customers if c.name == "Liam O'Connor")
    assert liam.stage == "active"

    assert maya.id is not None
    prof = storage.get_profile_360(maya.id)
    assert prof is not None
    assert len(prof.orders) == 1
    assert len(prof.notes) == 1
    assert len(prof.followups) == 1

    summary = storage.summary()
    assert summary["total_revenue"] == 1670.0
    assert summary["overdue_followups"] == 1

    csv_path = export_customers_csv(storage, tmp_path / "out.csv")
    assert "Maya Patel" in csv_path.read_text(encoding="utf-8")


def test_web_api_and_cli(tmp_path: Path) -> None:
    cfg = CrmConfig(db_path=tmp_path / "web_crm.db", vip_threshold=500.0)
    client = TestClient(create_web_app(config=cfg, seed_demo=True))
    assert client.get("/").status_code == 200

    cust = client.post(
        "/api/customers",
        json={"name": "Elena", "email": "elena@test.co", "company": "TestCo"},
    ).json()
    cid = cust["id"]
    client.post(
        "/api/orders",
        json={
            "customer_id": cid,
            "order_number": "ORD-9001",
            "description": "Bulk kit",
            "amount": 600.0,
        },
    )
    prof = client.get(f"/api/customers/{cid}").json()
    assert prof["customer"]["stage"] == "vip"
    assert prof["customer"]["total_spent"] == 600.0

    fup = client.post(
        "/api/followups",
        json={"customer_id": cid, "title": "Call back", "due_date": "2026-12-15"},
    ).json()
    assert client.post(f"/api/followups/{fup['id']}/complete").status_code == 200

    runner = CliRunner()
    cli_db = tmp_path / "cli_crm.db"
    assert runner.invoke(cli_app, ["seed-demo", "--db-path", str(cli_db)]).exit_code == 0
    res = runner.invoke(cli_app, ["customers", "--db-path", str(cli_db)])
    assert res.exit_code == 0
    assert "Maya Patel" in res.output
