
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    DateTime,
    ForeignKey,
    Index,
    text
)

from app.database import Base


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    password = Column(String(255), nullable=False)


class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    email = Column(String(150), unique=True, nullable=True)
    password = Column(String(255), nullable=True)


class Rider(Base):
    __tablename__ = "riders"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=True)
    password = Column(String(255), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    capacity = Column(Integer, default=2)
    last_location_update = Column(DateTime, nullable=True)


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)

    customer_id = Column(
        Integer, ForeignKey("customers.id"), nullable=False
    )

    restaurant_id = Column(
        Integer, ForeignKey("restaurants.id"), nullable=False
    )

    rider_id = Column(
        Integer, ForeignKey("riders.id"), nullable=True
    )

    status = Column(String(30), default="PLACED")
    total = Column(Float, nullable=False)

    idempotency_key = Column(
        String(100), unique=True, nullable=True
    )


class RiderOffer(Base):
    __tablename__ = "rider_offers"

    id = Column(Integer, primary_key=True, index=True)

    order_id = Column(
        Integer, ForeignKey("orders.id"), nullable=False
    )

    rider_id = Column(
        Integer, ForeignKey("riders.id"), nullable=False
    )

    status = Column(String(20), default="PENDING")
    created_at = Column(DateTime, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    accepted_at = Column(DateTime, nullable=True)


class PaymentEvent(Base):
    __tablename__ = "payment_events"

    __table_args__ = (
        Index(
            "uq_one_success_payment_per_order",
            "order_id",
            unique=True,
            sqlite_where=text("status = 'SUCCESS'")
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String(150), unique=True, nullable=False)

    order_id = Column(
        Integer, ForeignKey("orders.id"), nullable=False
    )

    amount = Column(Float, nullable=False)
    status = Column(String(30), default="SUCCESS")
    created_at = Column(DateTime, nullable=False)
