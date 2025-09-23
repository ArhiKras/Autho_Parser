"""
SQLAlchemy ORM models.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.dialects.sqlite import JSON as SQLITE_JSON

from .database import Base


class Listing(Base):
    __tablename__ = "listings"

    id = Column(Integer, primary_key=True, index=True)

    title = Column(String(512), nullable=True)
    price_text = Column(String(256), nullable=True)
    bail_text = Column(String(256), nullable=True)
    tax_text = Column(String(256), nullable=True)
    services_text = Column(String(256), nullable=True)
    address = Column(String(1024), nullable=True)
    description = Column(Text, nullable=True)
    images = Column(SQLITE_JSON, nullable=True)  # list[str]
    link = Column(String(1024), nullable=True, index=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"<Listing id={self.id} title={self.title!r}>"


