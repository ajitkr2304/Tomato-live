
from pydantic import BaseModel, EmailStr, Field
from typing import Literal


# CUSTOMER

class CustomerCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class CustomerLogin(BaseModel):
    email: EmailStr
    password: str


class CustomerResponse(BaseModel):
    id: int
    name: str
    email: EmailStr

    class Config:
        from_attributes = True


# RESTAURANT

class RestaurantCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class RestaurantLogin(BaseModel):
    email: EmailStr
    password: str


class RestaurantResponse(BaseModel):
    id: int
    name: str
    email: str | None = None

    class Config:
        from_attributes = True


# RIDER

class RiderCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    capacity: int = Field(default=2, ge=1, le=10)


class RiderLogin(BaseModel):
    email: EmailStr
    password: str


class RiderResponse(BaseModel):
    id: int
    name: str
    email: EmailStr | None = None
    latitude: float | None = None
    longitude: float | None = None
    capacity: int

    class Config:
        from_attributes = True


class RiderLocationUpdate(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


# ADMIN

class AdminLogin(BaseModel):
    email: EmailStr
    password: str


# TOKEN

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ORDER

class OrderCreate(BaseModel):
    customer_id: int
    restaurant_id: int
    total: float = Field(gt=0)


class OrderResponse(BaseModel):
    id: int
    customer_id: int
    restaurant_id: int
    rider_id: int | None = None
    status: str
    total: float

    class Config:
        from_attributes = True


class OrderStatusUpdate(BaseModel):
    status: Literal[
        "ACCEPTED",
        "READY",
        "PICKED_UP",
        "DELIVERED",
        "CANCELLED"
    ]


# RIDER OFFER

class RiderOfferResponse(BaseModel):
    offer_id: int
    order_id: int
    status: str
    expires_at: str


class RiderOfferListResponse(BaseModel):
    offers: list[RiderOfferResponse]


# PAYMENT

class PaymentData(BaseModel):
    order_id: int
    amount: float = Field(gt=0)


class PaymentWebhookRequest(BaseModel):
    id: str
    type: str
    data: PaymentData
