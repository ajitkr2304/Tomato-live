import os
import math
import json
import hmac
import hashlib
import asyncio
import time
from datetime import datetime, timedelta, timezone
from sqlalchemy.exc import IntegrityError

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    Header,
    Request
)
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from passlib.context import CryptContext
from jose import jwt, JWTError

from app.database import engine, Base, get_db
from app import models

from app.schemas import (
    CustomerCreate,
    CustomerLogin,
    CustomerResponse,
    TokenResponse,
    RestaurantCreate,
    RestaurantLogin,
    RestaurantResponse,
    RiderCreate,
    RiderLogin,
    RiderResponse,
    RiderLocationUpdate,
    OrderCreate,
    OrderResponse,
    OrderStatusUpdate,
    AdminLogin,
    PaymentWebhookRequest
)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

app = FastAPI(
    title="Tomato Live API",
    description="Food Delivery Dispatch and Live Tracking Backend",
    version="1.0.0"
)

Base.metadata.create_all(bind=engine)

SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    SECRET_KEY = "development-secret-change-before-deployment"

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

PAYMENT_WEBHOOK_SECRET = os.getenv(
    "PAYMENT_WEBHOOK_SECRET",
    "whsec_aiopen_r2_test"
)

ENABLE_EVAL_HOOKS = (
    os.getenv("ENABLE_EVAL_HOOKS", "false").lower() == "true"
)

ADMIN_EMAIL = os.getenv(
    "ADMIN_EMAIL",
    "admin@tomatolive.com"
)

ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def hash_password(password: str):
    return pwd_context.hash(password)


def verify_password(password: str, hashed_password: str):
    return pwd_context.verify(password, hashed_password)


def create_access_token(user_id, role):
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": expire
    }

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def authenticate_user(db, email, password, model, role):
    user = db.query(model).filter(model.email == email).first()

    if not user or not verify_password(password, user.password):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    return {
        "access_token": create_access_token(user.id, role),
        "token_type": "bearer"
    }


def get_current_user(
    authorization: str = Header(None),
    db: Session = Depends(get_db)
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Authentication token required"
        )

    token = authorization.split(" ", 1)[1]

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = payload.get("sub")
        role = payload.get("role")

        if not user_id or not role:
            raise HTTPException(401, "Invalid token")

        if role == "admin":
            return {
                "id": "admin",
                "role": "admin",
                "user": None
            }

        model_map = {
            "customer": models.Customer,
            "restaurant": models.Restaurant,
            "rider": models.Rider
        }

        model = model_map.get(role)

        if not model:
            raise HTTPException(401, "Invalid user role")

        user = db.query(model).filter(
            model.id == int(user_id)
        ).first()

        if not user:
            raise HTTPException(401, "User not found")

        return {
            "id": user.id,
            "role": role,
            "user": user
        }

    except (JWTError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )


def require_role(*roles):
    def role_checker(
        current_user=Depends(get_current_user)
    ):
        if current_user["role"] not in roles:
            raise HTTPException(
                status_code=403,
                detail="Permission denied"
            )

        return current_user

    return role_checker


def check_order_access(order, current_user):
    role = current_user["role"]
    user_id = current_user["id"]

    if role == "admin":
        return True

    if role == "customer" and order.customer_id == user_id:
        return True

    if role == "restaurant" and order.restaurant_id == user_id:
        return True

    if role == "rider" and order.rider_id == user_id:
        return True

    raise HTTPException(
        status_code=403,
        detail="You cannot access this order"
    )


def calculate_distance(lat1, lon1, lat2, lon2):
    radius = 6371

    lat1 = math.radians(lat1)
    lon1 = math.radians(lon1)
    lat2 = math.radians(lat2)
    lon2 = math.radians(lon2)

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return radius * 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to Tomato Live API",
        "status": "running",
        "docs": "/docs"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "Tomato Live"
    }


@app.get("/database-check")
def database_check(db: Session = Depends(get_db)):
    try:
        db.execute(
            __import__("sqlalchemy").text("SELECT 1")
        )

        return {
            "database": "connected",
            "status": "healthy",
            "tables": [
                "customers",
                "restaurants",
                "riders",
                "orders",
                "rider_offers",
                "payment_events"
            ]
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


# --------------------------------------------------
# CUSTOMER AUTHENTICATION
# --------------------------------------------------

@app.post(
    "/api/customers/register",
    response_model=CustomerResponse
)
def register_customer(
    data: CustomerCreate,
    db: Session = Depends(get_db)
):
    existing = db.query(models.Customer).filter(
        models.Customer.email == data.email
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Customer already exists"
        )

    customer = models.Customer(
        name=data.name,
        email=data.email,
        password=hash_password(data.password)
    )

    db.add(customer)
    db.commit()
    db.refresh(customer)

    return customer


@app.post(
    "/api/customers/login",
    response_model=TokenResponse
)
def login_customer(
    data: CustomerLogin,
    db: Session = Depends(get_db)
):
    return authenticate_user(
        db,
        data.email,
        data.password,
        models.Customer,
        "customer"
    )


# --------------------------------------------------
# RESTAURANT AUTHENTICATION
# --------------------------------------------------

@app.post(
    "/api/restaurants/register",
    response_model=RestaurantResponse
)
def register_restaurant(
    data: RestaurantCreate,
    db: Session = Depends(get_db)
):
    existing = db.query(models.Restaurant).filter(
        models.Restaurant.email == data.email
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Restaurant already exists"
        )

    restaurant = models.Restaurant(
        name=data.name,
        email=data.email,
        password=hash_password(data.password)
    )

    db.add(restaurant)
    db.commit()
    db.refresh(restaurant)

    return restaurant


@app.post(
    "/api/restaurants/login",
    response_model=TokenResponse
)
def login_restaurant(
    data: RestaurantLogin,
    db: Session = Depends(get_db)
):
    return authenticate_user(
        db,
        data.email,
        data.password,
        models.Restaurant,
        "restaurant"
    )


@app.get(
    "/api/restaurants",
    response_model=list[RestaurantResponse]
)
def list_restaurants(db: Session = Depends(get_db)):
    return db.query(models.Restaurant).all()


# --------------------------------------------------
# RIDER AUTHENTICATION
# --------------------------------------------------

@app.post(
    "/api/riders/register",
    response_model=RiderResponse
)
def register_rider(
    data: RiderCreate,
    db: Session = Depends(get_db)
):
    existing = db.query(models.Rider).filter(
        models.Rider.email == data.email
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Rider already exists"
        )

    rider = models.Rider(
        name=data.name,
        email=data.email,
        password=hash_password(data.password),
        capacity=data.capacity
    )

    db.add(rider)
    db.commit()
    db.refresh(rider)

    return rider


@app.post(
    "/api/riders/login",
    response_model=TokenResponse
)
def login_rider(
    data: RiderLogin,
    db: Session = Depends(get_db)
):
    return authenticate_user(
        db,
        data.email,
        data.password,
        models.Rider,
        "rider"
    )


@app.get(
    "/api/riders",
    response_model=list[RiderResponse]
)
def list_riders(
    current_user=Depends(require_role("admin")),
    db: Session = Depends(get_db)
):
    return db.query(models.Rider).all()


# --------------------------------------------------
# RIDER LOCATION
# --------------------------------------------------

@app.post("/api/riders/{rider_id}/location")
def update_rider_location(
    rider_id: int,
    data: RiderLocationUpdate,
    current_user=Depends(require_role("rider", "admin")),
    db: Session = Depends(get_db)
):
    if (
        current_user["role"] == "rider"
        and current_user["id"] != rider_id
    ):
        raise HTTPException(
            status_code=403,
            detail="You can only update your own location"
        )

    rider = db.query(models.Rider).filter(
        models.Rider.id == rider_id
    ).first()

    if not rider:
        raise HTTPException(404, "Rider not found")

    rider.latitude = data.latitude
    rider.longitude = data.longitude
    rider.last_location_update = utc_now()

    db.commit()

    # Automatically retry all READY orders after rider location update.
    created_offer_ids = retry_ready_orders(db, rider=rider)

    return {
        "message": "Rider location updated",
        "rider_id": rider.id,
        "latitude": rider.latitude,
        "longitude": rider.longitude,
        "created_offer_ids": created_offer_ids
    }

# --------------------------------------------------
# RIDER DISPATCH SYSTEM
# --------------------------------------------------

def create_rider_offer(db, order):
    now = utc_now()

    # Existing pending offer means no duplicate dispatch.
    existing_offer = db.query(models.RiderOffer).filter(
        models.RiderOffer.order_id == order.id,
        models.RiderOffer.status == "PENDING",
        models.RiderOffer.expires_at > now
    ).first()

    if existing_offer:
        return existing_offer

    # Expire old pending offers.
    old_offers = db.query(models.RiderOffer).filter(
        models.RiderOffer.order_id == order.id,
        models.RiderOffer.status == "PENDING"
    ).all()

    for old_offer in old_offers:
        old_offer.status = "EXPIRED"

    db.flush()

    # This demo uses Patna as the dispatch reference point.
    # Restaurant coordinates are not currently stored in the model.
    restaurant_lat = 25.5941
    restaurant_lon = 85.1376

    riders = db.query(models.Rider).filter(
        models.Rider.latitude.isnot(None),
        models.Rider.longitude.isnot(None),
        models.Rider.last_location_update.isnot(None)
    ).all()

    available_riders = []

    for rider in riders:
        if not rider.last_location_update:
            continue

        age = (now - rider.last_location_update).total_seconds()

        if age > 60:
            continue

        active_orders = db.query(models.Order).filter(
            models.Order.rider_id == rider.id,
            models.Order.status.in_([
                "ACCEPTED",
                "READY",
                "PICKED_UP"
            ])
        ).count()

        pending_offers = db.query(models.RiderOffer).filter(
            models.RiderOffer.rider_id == rider.id,
            models.RiderOffer.status == "PENDING",
            models.RiderOffer.expires_at > now
        ).count()

        capacity = rider.capacity or 2

        if active_orders + pending_offers >= capacity:
            continue

        distance = calculate_distance(
            restaurant_lat,
            restaurant_lon,
            rider.latitude,
            rider.longitude
        )

        available_riders.append((distance, rider))

    if not available_riders:
        return None

    available_riders.sort(key=lambda item: item[0])

    nearest_rider = available_riders[0][1]

    offer = models.RiderOffer(
        order_id=order.id,
        rider_id=nearest_rider.id,
        status="PENDING",
        created_at=now,
        expires_at=now + timedelta(seconds=30)
    )

    db.add(offer)
    db.commit()
    db.refresh(offer)

    return offer


def auto_assign_order(db, order):
    if order.status != "READY":
        return None

    if order.rider_id is not None:
        return None

    return create_rider_offer(db, order)


def retry_ready_orders(db, rider=None):
    ready_orders = db.query(models.Order).filter(
        models.Order.status == "READY",
        models.Order.rider_id.is_(None)
    ).order_by(models.Order.id.desc()).all()

    created = []

    for order in ready_orders:
        # Skip orders that already have an active pending offer.
        pending_offer = db.query(models.RiderOffer).filter(
            models.RiderOffer.order_id == order.id,
            models.RiderOffer.status == "PENDING"
        ).first()

        if pending_offer:
            continue

        offer = auto_assign_order(db, order)

        if offer:
            created.append(offer.id)

    return created


# --------------------------------------------------
# ORDER CREATION
# --------------------------------------------------

@app.post(
    "/api/orders",
    response_model=OrderResponse
)
def create_order(
    data: OrderCreate,
    idempotency_key: str = Header(
        None,
        alias="Idempotency-Key"
    ),
    current_user=Depends(require_role("customer")),
    db: Session = Depends(get_db)
):
    if not idempotency_key:
        raise HTTPException(
            status_code=400,
            detail="Idempotency-Key header is required"
        )

    existing = db.query(models.Order).filter(
        models.Order.idempotency_key == idempotency_key
    ).first()

    if existing:
        if existing.customer_id != current_user["id"]:
            raise HTTPException(
                status_code=409,
                detail="Idempotency key already used"
            )

        return existing

    if data.customer_id != current_user["id"]:
        raise HTTPException(
            status_code=403,
            detail="You can only create orders for yourself"
        )

    restaurant = db.query(models.Restaurant).filter(
        models.Restaurant.id == data.restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(404, "Restaurant not found")

    order = models.Order(
        customer_id=current_user["id"],
        restaurant_id=data.restaurant_id,
        total=data.total,
        status="PLACED",
        idempotency_key=idempotency_key
    )

    db.add(order)
    db.commit()
    db.refresh(order)

    return order


# --------------------------------------------------
# GET ORDER
# --------------------------------------------------

@app.get(
    "/api/orders/{order_id}",
    response_model=OrderResponse
)
def get_order(
    order_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    order = db.query(models.Order).filter(
        models.Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    check_order_access(order, current_user)

    return order


# --------------------------------------------------
# ORDER STATUS
# --------------------------------------------------

@app.post("/api/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    data: OrderStatusUpdate,
    current_user=Depends(
        require_role("restaurant", "rider", "admin")
    ),
    db: Session = Depends(get_db)
):
    order = db.query(models.Order).filter(
        models.Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    role = current_user["role"]
    user_id = current_user["id"]
    new_status = data.status

    if role == "restaurant":
        if order.restaurant_id != user_id:
            raise HTTPException(
                403,
                "You cannot update this order"
            )

        allowed_statuses = [
            "ACCEPTED",
            "READY",
            "CANCELLED"
        ]

    elif role == "rider":
        if order.rider_id != user_id:
            raise HTTPException(
                403,
                "You can only update your assigned orders"
            )

        allowed_statuses = [
            "PICKED_UP",
            "DELIVERED"
        ]

    else:
        allowed_statuses = [
            "ACCEPTED",
            "READY",
            "PICKED_UP",
            "DELIVERED",
            "CANCELLED"
        ]

    if new_status not in allowed_statuses:
        raise HTTPException(
            403,
            "You are not allowed to set this status"
        )

    allowed_transitions = {
        "PLACED": ["ACCEPTED", "CANCELLED"],
        "ACCEPTED": ["READY", "CANCELLED"],
        "READY": ["PICKED_UP", "CANCELLED"],
        "PICKED_UP": ["DELIVERED"],
        "DELIVERED": [],
        "CANCELLED": []
    }

    if new_status not in allowed_transitions.get(
        order.status, []
    ):
        raise HTTPException(
            400,
            f"Invalid status transition: {order.status} to {new_status}"
        )

    if new_status == "PICKED_UP" and order.rider_id is None:
        raise HTTPException(
            400,
            "Order has not been assigned to a rider"
        )

    order.status = new_status

    db.commit()
    db.refresh(order)

    offer = None

    if new_status == "READY":
        offer = auto_assign_order(db, order)

    return {
        "message": "Order status updated successfully",
        "order_id": order.id,
        "status": order.status,
        "offer_id": offer.id if offer else None
    }


# --------------------------------------------------
# GET RIDER OFFERS
# --------------------------------------------------

@app.get("/api/riders/{rider_id}/offers")
def get_rider_offers(
    rider_id: int,
    current_user=Depends(require_role("rider", "admin")),
    db: Session = Depends(get_db)
):
    if (
        current_user["role"] == "rider"
        and current_user["id"] != rider_id
    ):
        raise HTTPException(403, "Permission denied")

    now = utc_now()

    offers = db.query(models.RiderOffer).filter(
        models.RiderOffer.rider_id == rider_id,
        models.RiderOffer.status == "PENDING",
        models.RiderOffer.expires_at > now
    ).all()

    return {
        "offers": [
            {
                "offer_id": offer.id,
                "order_id": offer.order_id
            }
            for offer in offers
        ]
    }


# --------------------------------------------------
# ACCEPT RIDER OFFER
# --------------------------------------------------

@app.post(
    "/api/riders/{rider_id}/offers/{offer_id}/accept"
)
def accept_rider_offer(
    rider_id: int,
    offer_id: int,
    current_user=Depends(require_role("rider", "admin")),
    db: Session = Depends(get_db)
):
    if (
        current_user["role"] == "rider"
        and current_user["id"] != rider_id
    ):
        raise HTTPException(
            403,
            "You can only accept your own offers"
        )

    offer = db.query(models.RiderOffer).filter(
        models.RiderOffer.id == offer_id,
        models.RiderOffer.rider_id == rider_id
    ).first()

    if not offer:
        raise HTTPException(404, "Offer not found")

    now = utc_now()

    if offer.status != "PENDING":
        raise HTTPException(
            400,
            "Offer is no longer available"
        )

    if offer.expires_at <= now:
        offer.status = "EXPIRED"
        db.commit()

        raise HTTPException(
            400,
            "Offer has expired"
        )

    order = db.query(models.Order).filter(
        models.Order.id == offer.order_id
    ).with_for_update().first()

    if not order:
        raise HTTPException(404, "Order not found")

    if order.status != "READY" or order.rider_id is not None:
        offer.status = "CANCELLED"
        db.commit()

        raise HTTPException(
            409,
            "Order is no longer available"
        )

    rider = db.query(models.Rider).filter(
        models.Rider.id == rider_id
    ).first()

    if not rider:
        raise HTTPException(404, "Rider not found")

    active_orders = db.query(models.Order).filter(
        models.Order.rider_id == rider_id,
        models.Order.status.in_([
            "ACCEPTED",
            "READY",
            "PICKED_UP"
        ])
    ).count()

    capacity = rider.capacity or 2

    if active_orders >= capacity:
        raise HTTPException(
            400,
            "Rider capacity is full"
        )

    order.rider_id = rider_id

    offer.status = "ACCEPTED"
    offer.accepted_at = now

    other_offers = db.query(models.RiderOffer).filter(
        models.RiderOffer.order_id == order.id,
        models.RiderOffer.id != offer.id,
        models.RiderOffer.status == "PENDING"
    ).all()

    for other_offer in other_offers:
        other_offer.status = "CANCELLED"

    db.commit()

    return {
        "message": "Rider assigned successfully",
        "order_id": order.id,
        "rider_id": rider_id,
        "status": order.status
    }


# --------------------------------------------------
# CUSTOMER ORDER TRACKING (SSE)
# --------------------------------------------------

@app.get("/api/orders/{order_id}/track")
async def track_order(
    order_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    order = db.query(models.Order).filter(
        models.Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    check_order_access(order, current_user)

    async def event_stream():
        for _ in range(60):
            current_order = db.query(models.Order).filter(
                models.Order.id == order_id
            ).first()

            if not current_order:
                break

            tracking_data = {
                "order_id": current_order.id,
                "status": current_order.status,
                "rider_id": current_order.rider_id
            }

            if current_order.rider_id:
                rider = db.query(models.Rider).filter(
                    models.Rider.id == current_order.rider_id
                ).first()

                if rider:
                    tracking_data["rider_location"] = {
                        "latitude": rider.latitude,
                        "longitude": rider.longitude
                    }

            yield (
                "event: order_update\n"
                f"data: {json.dumps(tracking_data)}\n\n"
            )

            if current_order.status in [
                "DELIVERED",
                "CANCELLED"
            ]:
                break

            await asyncio.sleep(5)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive"
        }
    )



# --------------------------------------------------
# PAYMENT WEBHOOK - SECURE VERSION
# --------------------------------------------------

@app.post("/api/payments/webhook")
async def payment_webhook(
    request: Request,
    x_signature: str = Header(None, alias="X-Signature"),
    db: Session = Depends(get_db)
):
    raw_body = await request.body()

    if not x_signature:
        raise HTTPException(401, "Payment signature missing")

    try:
        parts = dict(
            item.strip().split("=", 1)
            for item in x_signature.split(",")
        )

        timestamp = parts["t"]
        signature = parts["v1"]
        timestamp_int = int(timestamp)

    except (ValueError, KeyError):
        raise HTTPException(401, "Invalid payment signature format")

    # 5-minute timestamp validation
    current_timestamp = int(time.time())

    if abs(current_timestamp - timestamp_int) > 300:
        raise HTTPException(401, "Webhook timestamp expired")

    # Verify HMAC signature
    expected_signature = hmac.new(
        PAYMENT_WEBHOOK_SECRET.encode(),
        f"{timestamp}.{raw_body.decode('utf-8')}".encode(),
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(expected_signature, signature):
        raise HTTPException(401, "Invalid payment signature")

    # Validate payload
    try:
        data = PaymentWebhookRequest.model_validate_json(raw_body)
    except Exception:
        raise HTTPException(400, "Invalid webhook payload")

    # Ignore other payment events
    if data.type != "payment.succeeded":
        return {
            "message": "Event ignored",
            "event_id": data.id
        }

    # Check duplicate event
    existing = db.query(models.PaymentEvent).filter(
        models.PaymentEvent.event_id == data.id
    ).first()

    if existing:
        return {
            "message": "Payment event already processed",
            "event_id": data.id
        }

    # Check order
    order = db.query(models.Order).filter(
        models.Order.id == data.data.order_id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    # Check payment amount
    if abs(order.total - data.data.amount) > 0.01:
        raise HTTPException(
            400,
            "Payment amount does not match order total"
        )

    # Check if order is already paid
    successful_payment = db.query(models.PaymentEvent).filter(
        models.PaymentEvent.order_id == order.id,
        models.PaymentEvent.status == "SUCCESS"
    ).first()

    if successful_payment:
        return {
            "message": "Order already paid",
            "order_id": order.id
        }

    # Create payment event
    payment = models.PaymentEvent(
        event_id=data.id,
        order_id=order.id,
        amount=data.data.amount,
        status="SUCCESS",
        created_at=utc_now()
    )

    db.add(payment)

    try:
        db.commit()

    except IntegrityError:
        db.rollback()

        existing = db.query(models.PaymentEvent).filter(
            models.PaymentEvent.event_id == data.id
        ).first()

        if existing:
            return {
                "message": "Payment event already processed",
                "event_id": data.id
            }

        raise HTTPException(
            409,
            "Payment transaction conflict"
        )

    return {
        "message": "Payment processed successfully",
        "event_id": data.id,
        "order_id": order.id,
        "amount": data.data.amount
    }

# --------------------------------------------------
# EVALUATION ACTORS
# --------------------------------------------------

@app.post("/api/eval/actors")
def create_eval_actors(
    data: dict,
    db: Session = Depends(get_db)
):
    if not ENABLE_EVAL_HOOKS:
        raise HTTPException(
            404,
            "Evaluation hooks are disabled"
        )

    riders_count = int(data.get("riders", 0))
    restaurants_count = int(data.get("restaurants", 0))
    customers_count = int(data.get("customers", 0))

    if (
        min(riders_count, restaurants_count, customers_count) < 0
        or max(riders_count, restaurants_count, customers_count) > 100
    ):
        raise HTTPException(
            400,
            "Invalid actor count"
        )

    near = data.get("near", {})
    latitude = float(near.get("lat", 25.5941))
    longitude = float(near.get("lng", 85.1376))

    capacity = int(data.get("rider_capacity", 2))

    if not 1 <= capacity <= 10:
        raise HTTPException(400, "Invalid rider capacity")

    result = {
        "customers": [],
        "restaurants": [],
        "riders": []
    }

    suffix = hashlib.sha256(
        os.urandom(16)
    ).hexdigest()[:12]

    for i in range(customers_count):
        email = f"eval_customer_{suffix}_{i}@tomatolive.test"

        customer = models.Customer(
            name=f"Evaluation Customer {i + 1}",
            email=email,
            password=hash_password("EvalPassword123")
        )

        db.add(customer)
        db.flush()

        result["customers"].append({
            "id": customer.id,
            "email": email,
            "token": create_access_token(
                customer.id,
                "customer"
            )
        })

    for i in range(restaurants_count):
        email = f"eval_restaurant_{suffix}_{i}@tomatolive.test"

        restaurant = models.Restaurant(
            name=f"Evaluation Restaurant {i + 1}",
            email=email,
            password=hash_password("EvalPassword123")
        )

        db.add(restaurant)
        db.flush()

        result["restaurants"].append({
            "id": restaurant.id,
            "email": email,
            "token": create_access_token(
                restaurant.id,
                "restaurant"
            )
        })

    for i in range(riders_count):
        email = f"eval_rider_{suffix}_{i}@tomatolive.test"

        rider = models.Rider(
            name=f"Evaluation Rider {i + 1}",
            email=email,
            password=hash_password("EvalPassword123"),
            latitude=latitude,
            longitude=longitude,
            capacity=capacity,
            last_location_update=utc_now()
        )

        db.add(rider)
        db.flush()

        result["riders"].append({
            "id": rider.id,
            "email": email,
            "token": create_access_token(
                rider.id,
                "rider"
            )
        })

    db.commit()

    return result


# --------------------------------------------------
# ADMIN LOGIN
# --------------------------------------------------

@app.post("/api/admin/login")
def login_admin(
    data: AdminLogin
):
    if not ADMIN_PASSWORD:
        raise HTTPException(
            503,
            "Admin password is not configured"
        )

    if (
        data.email != ADMIN_EMAIL
        or data.password != ADMIN_PASSWORD
    ):
        raise HTTPException(
            401,
            "Invalid admin credentials"
        )

    return {
        "access_token": create_access_token(
            "admin",
            "admin"
        ),
        "token_type": "bearer"
    }
