# Tomato Live – System Architecture

## 1. Overview

Tomato Live is a backend system designed to manage food orders, assign nearby delivery riders, track rider locations, and process payment events.

The application is developed using FastAPI, SQLAlchemy, and SQLite.

## 2. High-Level Architecture

```text
Customer / Restaurant / Rider
             |
             v
        FastAPI Backend
             |
     ---------------------
     |         |         |
     v         v         v
 Authentication Order   Payment
     |         |         |
     |         v         |
     |     Dispatch      |
     |     Service       |
     |         |         |
     |         v         |
     |     Rider Offers  |
     |         |         |
     ---------------------
             |
             v
       SQLAlchemy ORM
             |
             v
          SQLite DB
             |
             v
       SSE Tracking
```

## 3. Main Components

### Authentication Module
- Customer, restaurant, and rider registration.
- Login using credentials.
- JWT-based authentication for protected APIs.

### Order Management Module
- Creates new food orders.
- Supports Idempotency-Key to prevent duplicate order creation.
- Manages order status transitions.
- Stores order information in the database.

### Rider Dispatch Module
- Receives rider location updates.
- Finds eligible riders based on availability, distance, and capacity.
- Creates rider offers.
- Allows riders to accept offers.
- Prevents multiple successful assignments through database-backed checks.

### Live Tracking Module
- Uses Server-Sent Events (SSE).
- Sends order status and rider location updates to tracking clients.

### Payment Module
- Receives payment webhook events.
- Verifies HMAC-SHA256 signatures.
- Validates webhook timestamps.
- Prevents duplicate event processing.
- Stores successful payment events.

## 4. Database Design

Main database entities:

| Entity | Purpose |
|---|---|
| Customer | Stores customer information |
| Restaurant | Stores restaurant information |
| Rider | Stores rider details, availability, and location |
| Order | Stores order details and delivery status |
| RiderOffer | Stores rider dispatch offers |
| PaymentEvent | Stores payment webhook events |

Relationships:
- A customer can create multiple orders.
- A restaurant can receive multiple orders.
- A rider can handle multiple orders subject to capacity rules.
- An order can have rider offers.
- Payment events are associated with orders.

## 5. Order Processing Flow

1. Customer creates an order.
2. Backend validates the request.
3. Order is saved with PLACED status.
4. Restaurant updates the order to ACCEPTED and then READY.
5. Dispatch logic searches for an eligible nearby rider.
6. A rider offer is created.
7. Rider accepts the offer.
8. Order progresses to PICKED_UP.
9. Rider delivers the order.
10. Order status becomes DELIVERED.

## 6. Live Tracking Flow

1. Rider sends location updates to the backend.
2. Backend stores the latest rider coordinates.
3. Customer connects to the order tracking SSE endpoint.
4. Backend sends order status and rider location updates.

## 7. Payment Processing Flow

1. Payment provider sends a webhook.
2. Backend reads the raw request body.
3. Backend verifies the HMAC signature and timestamp.
4. Backend validates the payment event and amount.
5. Duplicate events are rejected or acknowledged without reprocessing.
6. A successful payment event is stored in the database.

## 8. Reliability and Data Integrity

- JWT authentication protects restricted endpoints.
- Idempotency keys help prevent duplicate order creation.
- Rider capacity checks help control assignments.
- Database constraints protect against duplicate successful payments.
- Webhook signatures help verify payment event authenticity.
- Transaction handling and rollback protect database consistency.

## 9. Technology Stack

- Python
- FastAPI
- SQLAlchemy
- SQLite
- Pydantic
- JWT
- HMAC-SHA256
- Server-Sent Events

## 10. Future Improvements

- PostgreSQL with PostGIS for scalable geographic queries.
- Redis and background workers for asynchronous dispatch.
- WebSocket support for bidirectional real-time communication.
- Message queues for high-volume order processing.
- Automated tests and monitoring.
- Production-grade deployment and database backups.