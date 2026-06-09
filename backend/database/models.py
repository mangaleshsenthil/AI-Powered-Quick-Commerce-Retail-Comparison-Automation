from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.session import Base


class ProductSnapshot(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    retailer: Mapped[str] = mapped_column(String(80), index=True)
    raw_title: Mapped[str | None] = mapped_column(Text)
    brand: Mapped[str | None] = mapped_column(String(160), index=True)
    product: Mapped[str | None] = mapped_column(String(180), index=True)
    quantity: Mapped[str | None] = mapped_column(String(80), index=True)
    availability: Mapped[str | None] = mapped_column(String(80))
    price: Mapped[str | None] = mapped_column(String(80))
    review: Mapped[str | None] = mapped_column(Text)
    rating: Mapped[float | None] = mapped_column(Float)
    delivery_time: Mapped[str | None] = mapped_column(String(80))
    url: Mapped[str | None] = mapped_column(Text)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    raw_json: Mapped[str] = mapped_column(Text, default="{}")


class ChatTurn(Base):
    __tablename__ = "chat_turns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[str] = mapped_column(String(80), index=True)
    role: Mapped[str] = mapped_column(String(30))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
