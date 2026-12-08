# small-business-crm

[![CI](https://github.com/Ruzen05/small-business-crm/actions/workflows/ci.yml/badge.svg)](https://github.com/Ruzen05/small-business-crm/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

A fast, zero-bloat CRM built for small businesses with SQLite, FastAPI, Pydantic, and Typer/Rich. Tracks customers, orders (with automatic LTV & VIP promotion), follow-up reminders with overdue detection, timestamped call/email notes, CSV exports, and a Customer 360 dashboard.

## Architecture

```mermaid
flowchart LR
    API["FastAPI Customer 360 & Rich CLI"] --> Repo["SQLite Foreign-Key Store"]
    Repo --> Cust["Customers (Lead / Active / VIP)"]
    Repo --> Ord["Orders -> Auto LTV & VIP Trigger"]
    Repo --> Fup["Follow-Up Tasks & Overdue Alerts"]
    Repo --> Notes["Call / Email / Meeting Notes"]
```

## Quickstart

```bash
uv sync --dev

# Seed sample small-business records & list customers
uv run sb-crm seed-demo
uv run sb-crm customers

# Start web dashboard on http://127.0.0.1:8000
uv run sb-crm serve
```

## Running Tests

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest -v
```
