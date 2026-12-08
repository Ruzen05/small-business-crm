"""Configuration settings for Small Business CRM."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()


class CrmConfig(BaseModel):
    """Database location, currency label, and automatic VIP spend threshold."""

    db_path: Path = Field(default_factory=lambda: Path("data/crm.db"))
    currency: str = "USD"
    vip_threshold: float = Field(default=1000.0, gt=0.0)

    @classmethod
    def from_env(cls) -> CrmConfig:
        """Load CRM configuration from environment variables."""
        return cls(
            db_path=Path(os.getenv("CRM_DB_PATH", "data/crm.db")),
            currency=os.getenv("CRM_CURRENCY", "USD"),
            vip_threshold=float(os.getenv("CRM_VIP_THRESHOLD", "1000.0")),
        )
