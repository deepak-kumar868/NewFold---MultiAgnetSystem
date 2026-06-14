from __future__ import annotations
"""
SQLAlchemy ORM models for the streaming & rental platform.

Tables:
    - customers: Platform users
    - movies: Content catalog
    - subscriptions: Customer subscription plans
    - rentals: Individual rental transactions
    - support_tickets: Human-handoff escalation tickets
"""

from datetime import datetime, timezone
from typing import Optional, List

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Declarative base for all models."""
    pass


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    subscriptions: Mapped[List["Subscription"]] = relationship(back_populates="customer")
    rentals: Mapped[List["Rental"]] = relationship(back_populates="customer")
    support_tickets: Mapped[List["SupportTicket"]] = relationship(back_populates="customer")

    def __repr__(self) -> str:
        return f"<Customer(id={self.id}, name='{self.name}')>"


class Movie(Base):
    __tablename__ = "movies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    genre: Mapped[str] = mapped_column(String(50), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    rating: Mapped[float] = mapped_column(Float, default=0.0)
    rental_price: Mapped[float] = mapped_column(Float, default=3.99)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    description: Mapped[str] = mapped_column(Text, default="")

    # Relationships
    rentals: Mapped[List["Rental"]] = relationship(back_populates="movie")

    def __repr__(self) -> str:
        return f"<Movie(id={self.id}, title='{self.title}')>"


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    plan: Mapped[str] = mapped_column(
        Enum("basic", "standard", "premium", name="plan_type"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        Enum("active", "cancelled", "expired", name="sub_status"),
        default="active",
    )
    start_date: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    end_date: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    customer: Mapped["Customer"] = relationship(back_populates="subscriptions")

    def __repr__(self) -> str:
        return f"<Subscription(id={self.id}, plan='{self.plan}', status='{self.status}')>"


class Rental(Base):
    __tablename__ = "rentals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    movie_id: Mapped[int] = mapped_column(ForeignKey("movies.id"), nullable=False)
    rented_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    returned_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)

    # Relationships
    customer: Mapped["Customer"] = relationship(back_populates="rentals")
    movie: Mapped["Movie"] = relationship(back_populates="rentals")

    def __repr__(self) -> str:
        return f"<Rental(id={self.id}, movie_id={self.movie_id})>"


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    conversation_id: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(
        Enum("open", "in_progress", "resolved", "closed", name="ticket_status"),
        default="open",
    )
    assigned_to: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    customer: Mapped["Customer"] = relationship(back_populates="support_tickets")

    def __repr__(self) -> str:
        return f"<SupportTicket(id={self.id}, status='{self.status}')>"
