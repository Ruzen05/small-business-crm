"""SQLite persistence and transactional queries for the Small Business CRM."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path

from small_business_crm.models import (
    Customer,
    CustomerNote,
    CustomerProfile360,
    FollowUp,
    Order,
)


class CrmStorage:
    """Thread-safe SQLite repository for customers, orders, follow-ups, & notes."""

    def __init__(self, db_path: Path, vip_threshold: float = 1000.0) -> None:
        self.db_path = db_path
        self.vip_threshold = vip_threshold
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS customers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    phone TEXT NOT NULL DEFAULT '',
                    company TEXT NOT NULL DEFAULT '',
                    stage TEXT NOT NULL DEFAULT 'lead',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    total_spent REAL NOT NULL DEFAULT 0.0,
                    order_count INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
                    order_number TEXT UNIQUE NOT NULL,
                    description TEXT NOT NULL,
                    amount REAL NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS followups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
                    title TEXT NOT NULL,
                    due_date TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    completed INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
                    channel TEXT NOT NULL,
                    body TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def create_customer(self, customer: Customer) -> Customer:
        """Insert a new customer record and return it with assigned ID."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO customers
                    (name, email, phone, company, stage, tags_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    customer.name.strip(),
                    customer.email.strip().lower(),
                    customer.phone.strip(),
                    customer.company.strip(),
                    customer.stage,
                    json.dumps(customer.tags),
                    customer.created_at.isoformat(),
                ),
            )
            customer.id = cur.lastrowid
        return customer

    def get_customer(self, customer_id: int) -> Customer | None:
        """Fetch a single customer by primary ID."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
        return self._row_to_customer(row) if row else None

    def list_customers(self, search: str | None = None, stage: str | None = None) -> list[Customer]:
        """List customers filtered by search term or lifecycle stage."""
        clauses: list[str] = []
        params: list[object] = []
        if search:
            clauses.append("(name LIKE ? OR email LIKE ? OR company LIKE ?)")
            like = f"%{search}%"
            params.extend([like, like, like])
        if stage:
            clauses.append("stage = ?")
            params.append(stage)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM customers {where} ORDER BY total_spent DESC, id DESC"
        with self._connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._row_to_customer(r) for r in rows]

    def create_order(self, order: Order) -> Order:
        """Insert an order and recalculate customer LTV + automatic VIP promotion."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO orders
                    (customer_id, order_number, description, amount, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    order.customer_id,
                    order.order_number.strip(),
                    order.description.strip(),
                    order.amount,
                    order.status,
                    order.created_at.isoformat(),
                ),
            )
            order.id = cur.lastrowid
            self._recompute_customer_stats(conn, order.customer_id)
        return order

    def _recompute_customer_stats(self, conn: sqlite3.Connection, customer_id: int) -> None:
        row = conn.execute(
            """
            SELECT COALESCE(SUM(amount), 0.0) AS spent, COUNT(*) AS cnt
            FROM orders
            WHERE customer_id = ? AND status != 'cancelled'
            """,
            (customer_id,),
        ).fetchone()
        spent = round(float(row["spent"]), 2)
        cnt = int(row["cnt"])
        cust = conn.execute("SELECT stage FROM customers WHERE id = ?", (customer_id,)).fetchone()
        stage = cust["stage"] if cust else "active"
        if spent >= self.vip_threshold:
            stage = "vip"
        elif cnt > 0 and stage == "lead":
            stage = "active"
        conn.execute(
            """
            UPDATE customers SET total_spent = ?, order_count = ?, stage = ?
            WHERE id = ?
            """,
            (spent, cnt, stage, customer_id),
        )

    def add_followup(self, followup: FollowUp) -> FollowUp:
        """Schedule a follow-up task for a customer."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO followups (customer_id, title, due_date, priority, completed)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    followup.customer_id,
                    followup.title.strip(),
                    followup.due_date.isoformat(),
                    followup.priority,
                    1 if followup.completed else 0,
                ),
            )
            followup.id = cur.lastrowid
        return followup

    def complete_followup(self, followup_id: int) -> bool:
        """Mark a follow-up reminder as completed."""
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE followups SET completed = 1 WHERE id = ?",
                (followup_id,),
            )
            return cur.rowcount > 0

    def list_followups(self, pending_only: bool = True) -> list[FollowUp]:
        """List scheduled follow-up reminders sorted by due date."""
        sql = "SELECT * FROM followups"
        if pending_only:
            sql += " WHERE completed = 0"
        sql += " ORDER BY due_date ASC, id ASC"
        with self._connect() as conn:
            rows = conn.execute(sql).fetchall()
        return [
            FollowUp(
                id=r["id"],
                customer_id=r["customer_id"],
                title=r["title"],
                due_date=date.fromisoformat(r["due_date"]),
                priority=r["priority"],
                completed=bool(r["completed"]),
            )
            for r in rows
        ]

    def add_note(self, note: CustomerNote) -> CustomerNote:
        """Attach an interaction note to a customer timeline."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO notes (customer_id, channel, body, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (note.customer_id, note.channel, note.body.strip(), note.created_at.isoformat()),
            )
            note.id = cur.lastrowid
        return note

    def get_profile_360(self, customer_id: int) -> CustomerProfile360 | None:
        """Load complete customer profile, orders, follow-ups, and notes."""
        cust = self.get_customer(customer_id)
        if cust is None:
            return None
        with self._connect() as conn:
            o_rows = conn.execute(
                "SELECT * FROM orders WHERE customer_id = ? ORDER BY id DESC",
                (customer_id,),
            ).fetchall()
            f_rows = conn.execute(
                "SELECT * FROM followups WHERE customer_id = ? ORDER BY due_date ASC",
                (customer_id,),
            ).fetchall()
            n_rows = conn.execute(
                "SELECT * FROM notes WHERE customer_id = ? ORDER BY id DESC",
                (customer_id,),
            ).fetchall()

        return CustomerProfile360(
            customer=cust,
            orders=[
                Order(
                    id=r["id"],
                    customer_id=r["customer_id"],
                    order_number=r["order_number"],
                    description=r["description"],
                    amount=r["amount"],
                    status=r["status"],
                    created_at=datetime.fromisoformat(r["created_at"]),
                )
                for r in o_rows
            ],
            followups=[
                FollowUp(
                    id=r["id"],
                    customer_id=r["customer_id"],
                    title=r["title"],
                    due_date=date.fromisoformat(r["due_date"]),
                    priority=r["priority"],
                    completed=bool(r["completed"]),
                )
                for r in f_rows
            ],
            notes=[
                CustomerNote(
                    id=r["id"],
                    customer_id=r["customer_id"],
                    channel=r["channel"],
                    body=r["body"],
                    created_at=datetime.fromisoformat(r["created_at"]),
                )
                for r in n_rows
            ],
        )

    def summary(self, today: date | None = None) -> dict[str, object]:
        """Compute business KPIs including overdue follow-ups and AOV."""
        ref = today or datetime.now(UTC).date()
        with self._connect() as conn:
            c_cnt = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
            o_row = conn.execute(
                "SELECT COUNT(*) AS cnt, COALESCE(SUM(amount), 0.0) AS rev "
                "FROM orders WHERE status != 'cancelled'"
            ).fetchone()
            overdue = conn.execute(
                "SELECT COUNT(*) FROM followups WHERE completed = 0 AND due_date < ?",
                (ref.isoformat(),),
            ).fetchone()[0]
            pending = conn.execute("SELECT COUNT(*) FROM followups WHERE completed = 0").fetchone()[
                0
            ]
        cnt = int(o_row["cnt"])
        rev = round(float(o_row["rev"]), 2)
        aov = round(rev / cnt, 2) if cnt > 0 else 0.0
        return {
            "total_customers": int(c_cnt),
            "total_orders": cnt,
            "total_revenue": rev,
            "average_order_value": aov,
            "pending_followups": int(pending),
            "overdue_followups": int(overdue),
        }

    @staticmethod
    def _row_to_customer(row: sqlite3.Row) -> Customer:
        return Customer(
            id=row["id"],
            name=row["name"],
            email=row["email"],
            phone=row["phone"],
            company=row["company"],
            stage=row["stage"],
            tags=json.loads(row["tags_json"]),
            total_spent=row["total_spent"],
            order_count=row["order_count"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )
