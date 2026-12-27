
from pydantic import BaseModel, EmailStr, Field


# Customer Schemas
class CustomerCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8)


class CustomerLogin(BaseModel):
    email: EmailStr
    password: str


class CustomerResponse(BaseModel):
    id: int
    name: str
    email: EmailStr

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: str


# Restaurant Schemas
class RestaurantCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)


class RestaurantResponse(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True


# Rider Schemas
class RiderCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    capacity: int = Field(default=2, ge=1, le=10)


class RiderResponse(BaseModel):
    id: int
    name: str
    latitude: float | None = None
    longitude: float | None = None
    capacity: int

    class Config:
        from_attributes = True


# Order Schemas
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

from typing import Literal
class OrderStatusUpdate(BaseModel):
    status: Literal[
        "ACCEPTED",
        "READY",
        "PICKED_UP",
        "DELIVERED",
        "CANCELLED"
    ]

class RiderLocationUpdate(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)