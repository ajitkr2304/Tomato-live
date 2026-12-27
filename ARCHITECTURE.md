
# Tomato Live – System Architecture

## 1. Project Overview

Tomato Live is a food delivery backend system developed using FastAPI and Python.

The system manages customers, restaurants, riders, food orders, rider allocation, and delivery tracking.

## 2. Technology Stack

- Backend: Python, FastAPI
- Database: SQLite
- ORM: SQLAlchemy
- Authentication: JWT
- Password Security: Bcrypt
- API Documentation: Swagger / OpenAPI
- Server: Uvicorn

## 3. High-Level Architecture

```mermaid
flowchart TD
    A[Customer / Restaurant / Rider] --> B[FastAPI Application]
    B --> C[API Routes]
    C --> D[Business Logic]
    D --> E[SQLAlchemy ORM]
    E --> F[(SQLite Database)]
    D --> G[Rider Assignment]
    G --> H[Rider Location and Tracking]
```

## 4. Application Modules

### Customer Module
- Customer registration
- Customer login
- JWT token generation

### Restaurant Module
- Create restaurant
- Retrieve restaurant list

### Rider Module
- Create rider
- Retrieve riders
- Update rider location
- Check online/offline status

### Order Module
- Create food orders
- Prevent duplicate order creation using Idempotency-Key
- Retrieve order details
- Update order status

### Rider Assignment Module
- Manual rider assignment
- Automatic rider assignment
- Check rider availability
- Check rider delivery capacity

### Tracking Module
- Retrieve rider coordinates
- Check rider online/offline status
- Track assigned rider through order ID

## 5. Order Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PLACED
    PLACED --> ACCEPTED
    ACCEPTED --> READY
    READY --> PICKED_UP
    PICKED_UP --> DELIVERED
    PLACED --> CANCELLED
    ACCEPTED --> CANCELLED
```

## 6. Automatic Rider Assignment

The current implementation:

1. Receives an order ID.
2. Checks whether the order exists.
3. Checks whether a rider is already assigned.
4. Retrieves available riders.
5. Checks whether riders are online.
6. Checks their active order count and capacity.
7. Selects an eligible rider with the fewest active orders.
8. Assigns the selected rider to the order.

## 7. Rider Availability

A rider is considered online when their latest location update is within the last 60 seconds.

Riders without a recent location update are considered offline.

## 8. Database Design

### Customers
- id
- name
- email
- password

### Restaurants
- id
- name

### Riders
- id
- name
- latitude
- longitude
- capacity
- last_location_update

### Orders
- id
- customer_id
- restaurant_id
- rider_id
- status
- total
- idempotency_key

## 9. API Documentation

FastAPI automatically generates interactive API documentation.

Local Swagger URL:

http://127.0.0.1:8000/docs

## 10. Current Implementation and Future Improvements

The current version provides basic customer authentication, order management, rider assignment, location updates, and REST-based tracking.

Planned improvements:

- Queue-based asynchronous dispatch workers
- Rider offer management with 30-second expiry
- Concurrency-safe rider assignment
- Redis-based rider location management
- Real-time tracking using WebSocket or SSE
- ETA calculation
- Signed payment webhook processing
- AI-powered customer support
- Automated integration and load testing

## 11. Developer

Ajit Kumar

GitHub:
https://github.com/ajitkr2304
