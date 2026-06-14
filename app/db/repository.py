from __future__ import annotations
"""
Async repository layer for database operations.

Provides typed query methods used by tools. All methods accept
an AsyncSession and return domain objects.
"""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Customer, Movie, Rental, Subscription, SupportTicket


# ── Catalog ──────────────────────────────────────────────────────────────────

async def search_movies(
    session: AsyncSession,
    query: str | None = None,
    genre: str | None = None,
    year: int | None = None,
    limit: int = 10,
) -> list[Movie]:
    """Search movies by title keyword, genre, and/or year."""
    stmt = select(Movie).where(Movie.is_available == True)  # noqa: E712

    if query:
        stmt = stmt.where(Movie.title.ilike(f"%{query}%"))
    if genre:
        stmt = stmt.where(Movie.genre.ilike(f"%{genre}%"))
    if year:
        stmt = stmt.where(Movie.year == year)

    stmt = stmt.limit(limit)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_movie_by_id(session: AsyncSession, movie_id: int) -> Movie | None:
    """Get a single movie by ID."""
    return await session.get(Movie, movie_id)


# ── Subscriptions ────────────────────────────────────────────────────────────

async def get_customer_subscription(
    session: AsyncSession, customer_id: int
) -> Subscription | None:
    """Get the active subscription for a customer."""
    stmt = (
        select(Subscription)
        .where(Subscription.customer_id == customer_id)
        .where(Subscription.status == "active")
        .order_by(Subscription.start_date.desc())
        .limit(1)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def cancel_subscription(
    session: AsyncSession, customer_id: int
) -> Subscription | None:
    """Cancel a customer's active subscription."""
    sub = await get_customer_subscription(session, customer_id)
    if sub:
        sub.status = "cancelled"
        sub.end_date = datetime.now(timezone.utc)
        await session.flush()
    return sub


async def upgrade_subscription(
    session: AsyncSession, customer_id: int, new_plan: str
) -> Subscription | None:
    """Upgrade a customer's subscription to a new plan."""
    sub = await get_customer_subscription(session, customer_id)
    if sub:
        sub.plan = new_plan
        await session.flush()
    return sub


# ── Rentals ──────────────────────────────────────────────────────────────────

async def get_rental_history(
    session: AsyncSession, customer_id: int, limit: int = 10
) -> list[Rental]:
    """Get rental history for a customer, most recent first."""
    stmt = (
        select(Rental)
        .where(Rental.customer_id == customer_id)
        .order_by(Rental.rented_at.desc())
        .limit(limit)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_rental_by_id(session: AsyncSession, rental_id: int) -> Rental | None:
    """Get a single rental by ID."""
    return await session.get(Rental, rental_id)


# ── Customers ────────────────────────────────────────────────────────────────

async def get_customer_by_id(session: AsyncSession, customer_id: int) -> Customer | None:
    """Get a customer by ID."""
    return await session.get(Customer, customer_id)


# ── Support Tickets ──────────────────────────────────────────────────────────

async def create_support_ticket(
    session: AsyncSession,
    customer_id: int,
    conversation_id: str,
    summary: str,
    reason: str = "",
) -> SupportTicket:
    """Create a new support ticket for human handoff."""
    ticket = SupportTicket(
        customer_id=customer_id,
        conversation_id=conversation_id,
        summary=summary,
        reason=reason,
        status="open",
    )
    session.add(ticket)
    await session.flush()
    return ticket


# ── Seed Data ────────────────────────────────────────────────────────────────

async def seed_data(session: AsyncSession) -> None:
    """Insert demo data if the database is empty."""
    existing = await session.execute(select(Customer).limit(1))
    if not existing.scalar_one_or_none():
        # Customers
        customers = [
            Customer(id=1, name="Deepak Kumar", email="deepak@example.com"),
            Customer(id=2, name="Bob Smith", email="bob@example.com"),
            Customer(id=3, name="Charlie Davis", email="charlie@example.com"),
        ]
        session.add_all(customers)

        # Movies
        movies = [
            Movie(id=1, title="The Matrix", genre="Action", year=1999, rating=8.7, rental_price=3.99, description="A computer hacker learns about the true nature of reality."),
            Movie(id=2, title="Inception", genre="Sci-Fi", year=2010, rating=8.8, rental_price=4.99, description="A thief who steals corporate secrets through dream-sharing technology."),
            Movie(id=3, title="The Shawshank Redemption", genre="Drama", year=1994, rating=9.3, rental_price=3.99, description="Two imprisoned men bond over a number of years."),
            Movie(id=4, title="Interstellar", genre="Sci-Fi", year=2014, rating=8.6, rental_price=4.99, description="A team of explorers travel through a wormhole in space."),
            Movie(id=5, title="The Dark Knight", genre="Action", year=2008, rating=9.0, rental_price=3.99, description="Batman must accept one of the greatest psychological tests of his ability to fight injustice."),
            Movie(id=6, title="Pulp Fiction", genre="Crime", year=1994, rating=8.9, rental_price=3.99, description="The lives of two mob hitmen, a boxer, and a pair of diner bandits intertwine."),
            Movie(id=7, title="Forrest Gump", genre="Drama", year=1994, rating=8.8, rental_price=3.99, description="The story of a man with a low IQ who accomplished great things."),
            Movie(id=8, title="The Godfather", genre="Crime", year=1972, rating=9.2, rental_price=2.99, description="The aging patriarch of an organized crime dynasty transfers control."),
            Movie(id=9, title="Avengers: Endgame", genre="Action", year=2019, rating=8.4, rental_price=5.99, description="The Avengers assemble once more to reverse Thanos' actions."),
            Movie(id=10, title="Parasite", genre="Thriller", year=2019, rating=8.5, rental_price=4.99, description="Greed and class discrimination threaten a symbiotic relationship."),
        ]
        session.add_all(movies)

        # Subscriptions
        subscriptions = [
            Subscription(id=1, customer_id=1, plan="premium", status="active"),
            Subscription(id=2, customer_id=2, plan="basic", status="active"),
            Subscription(id=3, customer_id=3, plan="standard", status="cancelled"),
        ]
        session.add_all(subscriptions)

        # Rentals
        rentals = [
            Rental(id=1, customer_id=1, movie_id=1, amount=3.99, rented_at=datetime(2025, 1, 10, tzinfo=timezone.utc), returned_at=datetime(2025, 1, 12, tzinfo=timezone.utc)),
            Rental(id=2, customer_id=1, movie_id=2, amount=4.99, rented_at=datetime(2025, 2, 5, tzinfo=timezone.utc), returned_at=datetime(2025, 2, 7, tzinfo=timezone.utc)),
            Rental(id=3, customer_id=2, movie_id=5, amount=3.99, rented_at=datetime(2025, 3, 15, tzinfo=timezone.utc)),
            Rental(id=4, customer_id=1, movie_id=4, amount=4.99, rented_at=datetime(2025, 4, 20, tzinfo=timezone.utc), returned_at=datetime(2025, 4, 22, tzinfo=timezone.utc)),
            Rental(id=5, customer_id=3, movie_id=3, amount=3.99, rented_at=datetime(2025, 5, 1, tzinfo=timezone.utc)),
        ]
        session.add_all(rentals)

    await ensure_demo_subscription(session, customer_id=1)
    await session.flush()


async def ensure_demo_subscription(session: AsyncSession, customer_id: int = 1) -> None:
    """Reset demo customer subscription to a predictable active premium plan."""
    stmt = (
        select(Subscription)
        .where(Subscription.customer_id == customer_id)
        .order_by(Subscription.id.asc())
        .limit(1)
    )
    result = await session.execute(stmt)
    sub = result.scalar_one_or_none()
    if sub:
        sub.plan = "premium"
        sub.status = "active"
        sub.end_date = None
        return

    session.add(
        Subscription(
            customer_id=customer_id,
            plan="premium",
            status="active",
        )
    )
