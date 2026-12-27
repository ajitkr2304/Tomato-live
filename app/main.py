
import os
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from passlib.context import CryptContext
from jose import jwt

from app.database import engine, Base, get_db
from app import models

from app.schemas import (
    CustomerCreate,
    CustomerLogin,
    CustomerResponse,
    TokenResponse,
    RestaurantCreate,
    RestaurantResponse,
    RiderCreate,
    RiderResponse,
    OrderCreate,
    OrderResponse,
    OrderStatusUpdate,
    RiderLocationUpdate
)


app = FastAPI(
    title="Tomato Live API",
    description="Food Order Dispatch and Live Tracking Backend",
    version="1.3.0"
)


pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)


# JWT Configuration
SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY environment variable is not set"
    )

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30


# Create Database Tables
@app.on_event("startup")
def create_tables():
    Base.metadata.create_all(bind=engine)


# Helper: Calculate Rider Online Status
def calculate_rider_status(rider):
    if rider.last_location_update is None:
        return "OFFLINE"

    last_update = rider.last_location_update

    if last_update.tzinfo is None:
        last_update = last_update.replace(
            tzinfo=timezone.utc
        )

    difference = (
        datetime.now(timezone.utc) - last_update
    ).total_seconds()

    return "ONLINE" if 0 <= difference <= 60 else "OFFLINE"


# Home
@app.get("/")
def home():
    return {
        "message": "Welcome to Tomato Live Backend",
        "status": "Running"
    }


# Health
@app.get("/health")
def health():
    return {"status": "healthy"}


# Database Check
@app.get("/database-check")
def database_check():
    return {
        "database": "connected",
        "tables": list(Base.metadata.tables.keys())
    }


# Customer Registration
@app.post(
    "/api/customers/register",
    response_model=CustomerResponse
)
def register_customer(
    customer: CustomerCreate,
    db: Session = Depends(get_db)
):
    existing = db.query(models.Customer).filter(
        models.Customer.email == customer.email
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    new_customer = models.Customer(
        name=customer.name,
        email=customer.email,
        password=pwd_context.hash(customer.password)
    )

    db.add(new_customer)
    db.commit()
    db.refresh(new_customer)

    return new_customer


# JWT Token
def create_access_token(data: dict):
    to_encode = data.copy()

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    to_encode.update({"exp": expire})

    return jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


# Customer Login
@app.post(
    "/api/customers/login",
    response_model=TokenResponse
)
def login_customer(
    customer: CustomerLogin,
    db: Session = Depends(get_db)
):
    existing = db.query(models.Customer).filter(
        models.Customer.email == customer.email
    ).first()

    if not existing or not pwd_context.verify(
        customer.password,
        existing.password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    token = create_access_token({
        "sub": str(existing.id),
        "role": "customer"
    })

    return {
        "access_token": token,
        "token_type": "bearer"
    }


# Create Restaurant
@app.post(
    "/api/restaurants",
    response_model=RestaurantResponse
)
def create_restaurant(
    restaurant: RestaurantCreate,
    db: Session = Depends(get_db)
):
    new_restaurant = models.Restaurant(
        name=restaurant.name
    )

    db.add(new_restaurant)
    db.commit()
    db.refresh(new_restaurant)

    return new_restaurant


# Get Restaurants
@app.get(
    "/api/restaurants",
    response_model=list[RestaurantResponse]
)
def get_restaurants(
    db: Session = Depends(get_db)
):
    return db.query(models.Restaurant).all()


# Create Rider
@app.post(
    "/api/riders",
    response_model=RiderResponse
)
def create_rider(
    rider: RiderCreate,
    db: Session = Depends(get_db)
):
    new_rider = models.Rider(
        name=rider.name,
        capacity=rider.capacity
    )

    db.add(new_rider)
    db.commit()
    db.refresh(new_rider)

    return new_rider


# Get Riders
@app.get(
    "/api/riders",
    response_model=list[RiderResponse]
)
def get_riders(
    db: Session = Depends(get_db)
):
    return db.query(models.Rider).all()


# Create Order
@app.post(
    "/api/orders",
    response_model=OrderResponse
)
def create_order(
    order: OrderCreate,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key"
    ),
    db: Session = Depends(get_db)
):
    if not idempotency_key.strip():
        raise HTTPException(
            status_code=400,
            detail="Idempotency-Key cannot be empty"
        )

    existing_order = db.query(models.Order).filter(
        models.Order.idempotency_key == idempotency_key
    ).first()

    if existing_order:
        return existing_order

    customer = db.query(models.Customer).filter(
        models.Customer.id == order.customer_id
    ).first()

    if not customer:
        raise HTTPException(
            status_code=404,
            detail="Customer not found"
        )

    restaurant = db.query(models.Restaurant).filter(
        models.Restaurant.id == order.restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    new_order = models.Order(
        customer_id=order.customer_id,
        restaurant_id=order.restaurant_id,
        total=order.total,
        status="PLACED",
        idempotency_key=idempotency_key
    )

    db.add(new_order)

    try:
        db.commit()
        db.refresh(new_order)

    except Exception:
        db.rollback()

        existing_order = db.query(models.Order).filter(
            models.Order.idempotency_key == idempotency_key
        ).first()

        if existing_order:
            return existing_order

        raise HTTPException(
            status_code=409,
            detail="Could not create order"
        )

    return new_order


# Get Order
@app.get(
    "/api/orders/{order_id}",
    response_model=OrderResponse
)
def get_order(
    order_id: int,
    db: Session = Depends(get_db)
):
    order = db.query(models.Order).filter(
        models.Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    return order


# Manual Rider Assignment
@app.post(
    "/api/orders/{order_id}/assign-rider/{rider_id}"
)
def assign_rider_to_order(
    order_id: int,
    rider_id: int,
    db: Session = Depends(get_db)
):
    order = db.query(models.Order).filter(
        models.Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    rider = db.query(models.Rider).filter(
        models.Rider.id == rider_id
    ).first()

    if not rider:
        raise HTTPException(
            status_code=404,
            detail="Rider not found"
        )

    if order.status not in ["PLACED", "ACCEPTED"]:
        raise HTTPException(
            status_code=409,
            detail="Rider cannot be assigned at this order status"
        )

    if order.rider_id is not None:
        raise HTTPException(
            status_code=409,
            detail="A rider is already assigned to this order"
        )

    order.rider_id = rider.id

    db.commit()
    db.refresh(order)

    return {
        "message": "Rider assigned successfully",
        "order_id": order.id,
        "rider_id": rider.id,
        "rider_name": rider.name,
        "order_status": order.status
    }


# Automatic Rider Assignment
@app.post(
    "/api/orders/{order_id}/auto-assign-rider"
)
def auto_assign_rider(
    order_id: int,
    db: Session = Depends(get_db)
):
    order = db.query(models.Order).filter(
        models.Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order.status not in ["PLACED", "ACCEPTED"]:
        raise HTTPException(
            status_code=409,
            detail="Order is not available for rider assignment"
        )

    if order.rider_id is not None:
        raise HTTPException(
            status_code=409,
            detail="A rider is already assigned to this order"
        )

    riders = db.query(models.Rider).all()

    available_riders = []

    active_statuses = [
        "PLACED",
        "ACCEPTED",
        "READY",
        "PICKED_UP"
    ]

    for rider in riders:

        if calculate_rider_status(rider) != "ONLINE":
            continue

        if rider.latitude is None or rider.longitude is None:
            continue

        active_orders = db.query(models.Order).filter(
            models.Order.rider_id == rider.id,
            models.Order.status.in_(active_statuses)
        ).count()

        if active_orders >= (rider.capacity or 0):
            continue

        available_riders.append(
            (rider, active_orders)
        )

    if not available_riders:
        raise HTTPException(
            status_code=409,
            detail="No available online riders found"
        )

    selected_rider, active_count = min(
        available_riders,
        key=lambda item: item[1]
    )

    order.rider_id = selected_rider.id

    db.commit()
    db.refresh(order)

    return {
        "message": "Rider automatically assigned successfully",
        "order_id": order.id,
        "rider_id": selected_rider.id,
        "rider_name": selected_rider.name,
        "active_orders_before_assignment": active_count,
        "rider_capacity": selected_rider.capacity,
        "order_status": order.status
    }


# Update Order Status
@app.post(
    "/api/orders/{order_id}/status",
    response_model=OrderResponse
)
def update_order_status(
    order_id: int,
    data: OrderStatusUpdate,
    db: Session = Depends(get_db)
):
    order = db.query(models.Order).filter(
        models.Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    allowed_transitions = {
        "PLACED": ["ACCEPTED", "CANCELLED"],
        "ACCEPTED": ["READY", "CANCELLED"],
        "READY": ["PICKED_UP"],
        "PICKED_UP": ["DELIVERED"],
        "DELIVERED": [],
        "CANCELLED": []
    }

    if data.status not in allowed_transitions.get(
        order.status,
        []
    ):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot change status from {order.status} to {data.status}"
        )

    order.status = data.status

    db.commit()
    db.refresh(order)

    return order


# Update Rider Location
@app.post(
    "/api/riders/{rider_id}/location"
)
def update_rider_location(
    rider_id: int,
    data: RiderLocationUpdate,
    db: Session = Depends(get_db)
):
    rider = db.query(models.Rider).filter(
        models.Rider.id == rider_id
    ).first()

    if not rider:
        raise HTTPException(
            status_code=404,
            detail="Rider not found"
        )

    rider.latitude = data.latitude
    rider.longitude = data.longitude
    rider.last_location_update = datetime.now(timezone.utc)

    db.commit()
    db.refresh(rider)

    return {
        "message": "Rider location updated successfully",
        "rider_id": rider.id,
        "latitude": rider.latitude,
        "longitude": rider.longitude,
        "last_location_update": (
            rider.last_location_update.isoformat()
            if rider.last_location_update else None
        )
    }


# Check Rider Online / Offline Status
@app.get(
    "/api/riders/{rider_id}/status"
)
def get_rider_status(
    rider_id: int,
    db: Session = Depends(get_db)
):
    rider = db.query(models.Rider).filter(
        models.Rider.id == rider_id
    ).first()

    if not rider:
        raise HTTPException(
            status_code=404,
            detail="Rider not found"
        )

    return {
        "rider_id": rider.id,
        "name": rider.name,
        "status": calculate_rider_status(rider),
        "last_location_update": (
            rider.last_location_update.isoformat()
            if rider.last_location_update else None
        )
    }


# Live Rider Tracking
@app.get(
    "/api/riders/{rider_id}/track"
)
def track_rider(
    rider_id: int,
    db: Session = Depends(get_db)
):
    rider = db.query(models.Rider).filter(
        models.Rider.id == rider_id
    ).first()

    if not rider:
        raise HTTPException(
            status_code=404,
            detail="Rider not found"
        )

    return {
        "rider_id": rider.id,
        "name": rider.name,
        "latitude": rider.latitude,
        "longitude": rider.longitude,
        "status": calculate_rider_status(rider),
        "last_location_update": (
            rider.last_location_update.isoformat()
            if rider.last_location_update else None
        )
    }


# Order-wise Rider Tracking
@app.get(
    "/api/orders/{order_id}/track"
)
def track_order(
    order_id: int,
    db: Session = Depends(get_db)
):
    order = db.query(models.Order).filter(
        models.Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order.rider_id is None:
        raise HTTPException(
            status_code=404,
            detail="No rider assigned to this order"
        )

    rider = db.query(models.Rider).filter(
        models.Rider.id == order.rider_id
    ).first()

    if not rider:
        raise HTTPException(
            status_code=404,
            detail="Assigned rider not found"
        )

    return {
        "order_id": order.id,
        "order_status": order.status,
        "rider": {
            "rider_id": rider.id,
            "name": rider.name,
            "status": calculate_rider_status(rider),
            "latitude": rider.latitude,
            "longitude": rider.longitude,
            "last_location_update": (
                rider.last_location_update.isoformat()
                if rider.last_location_update else None
            )
        }
    }
