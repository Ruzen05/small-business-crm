"""Typer + Rich CLI for Small Business CRM operations."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from small_business_crm.config import CrmConfig
from small_business_crm.models import Customer
from small_business_crm.services.crm import create_storage, export_customers_csv, seed_demo_data
from small_business_crm.web import create_web_app

app = typer.Typer(
    name="sb-crm",
    help="Manage small-business customers, orders, follow-ups, and interaction notes.",
    no_args_is_help=True,
)
console = Console()


def _storage(db_path: Path | None):
    cfg = CrmConfig.from_env()
    if db_path is not None:
        cfg = cfg.model_copy(update={"db_path": db_path})
    return create_storage(cfg)


@app.command("seed-demo")
def seed_demo(db_path: Annotated[Path | None, typer.Option()] = None) -> None:
    """Populate SQLite with sample small-business customers, orders, & follow-ups."""
    st = _storage(db_path)
    counts = seed_demo_data(st)
    console.print(f"[green]CRM Demo seeded:[/green] {counts}")


@app.command("add-customer")
def add_customer(
    name: Annotated[str, typer.Argument()],
    email: Annotated[str, typer.Argument()],
    company: Annotated[str, typer.Option()] = "",
    db_path: Annotated[Path | None, typer.Option()] = None,
) -> None:
    """Create a new customer record."""
    st = _storage(db_path)
    cust = st.create_customer(Customer(name=name, email=email, company=company))
    console.print(f"[green]Created customer #{cust.id}[/green]: {cust.name} <{cust.email}>")


@app.command()
def customers(
    search: Annotated[str | None, typer.Option("-q", "--search")] = None,
    db_path: Annotated[Path | None, typer.Option()] = None,
) -> None:
    """Display CRM customer directory sorted by Lifetime Value."""
    st = _storage(db_path)
    table = Table(title="CRM Customers")
    table.add_column("ID", justify="right")
    table.add_column("Name", style="cyan")
    table.add_column("Company")
    table.add_column("Stage", style="magenta")
    table.add_column("Orders", justify="right")
    table.add_column("LTV", justify="right", style="green")
    for c in st.list_customers(search=search):
        table.add_row(
            str(c.id),
            c.name,
            c.company or "-",
            c.stage.upper(),
            str(c.order_count),
            f"${c.total_spent:,.2f}",
        )
    console.print(table)


@app.command("export-csv")
def export_csv(
    output: Annotated[Path, typer.Argument()] = Path("exports/customers.csv"),
    db_path: Annotated[Path | None, typer.Option()] = None,
) -> None:
    """Export CRM customers and LTV metrics to CSV."""
    st = _storage(db_path)
    path = export_customers_csv(st, output)
    console.print(f"[green]Exported CRM CSV to[/green] {path}")


@app.command()
def serve(
    host: Annotated[str, typer.Option()] = "127.0.0.1",
    port: Annotated[int, typer.Option()] = 8000,
    demo: Annotated[bool, typer.Option("--demo")] = True,
) -> None:
    """Launch the FastAPI CRM web interface."""
    uvicorn.run(create_web_app(seed_demo=demo), host=host, port=port)
