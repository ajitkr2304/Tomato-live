# Tomato Live – Order Dispatch & Live Tracking Backend

Tomato Live is a backend application built using FastAPI and SQLAlchemy. It manages food orders, rider assignment, live rider tracking, and payment webhook processing.

## Features

- Customer, restaurant, and rider registration and login.
- JWT-based authentication.
- Order creation with Idempotency-Key support.
- Order status management.
- Rider location updates.
- Rider dispatch offers and acceptance.
- Rider capacity management.
- Live order tracking using Server-Sent Events (SSE).
- Secure payment webhook verification using HMAC-SHA256.
- Duplicate payment event protection.
- Interactive API documentation using Swagger UI.

## Technology Stack

- Python
- FastAPI
- SQLAlchemy
- SQLite
- JWT Authentication
- Pydantic
- HMAC-SHA256
- Server-Sent Events (SSE)

## Project Structure
Tomato-live/
│
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   └── schemas.py
│
├── requirements.txt
├── README.md
└── ARCHITECTURE.md

## Installation

Clone the repository:

git clone https://github.com/ajitkr2304/Tomato-live.git
cd Tomato-live

Create and activate a virtual environment:

python -m venv venv


Windows:


.\venv\Scripts\Activate.ps1

Install dependencies:

pip install -r requirements.txt

## Environment Variables

Configure the following environment variables before running the application:

SECRET_KEY=your-secure-secret-key
PAYMENT_WEBHOOK_SECRET=your-payment-webhook-secret
ENABLE_EVAL_HOOKS=false

Use secure secrets in production. Do not commit real secrets to GitHub.

## Run the Application

uvicorn app.main:app --reload

Application URL:


http://127.0.0.1:8000


Swagger API documentation:

http://127.0.0.1:8000/docs

## Main API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | /api/orders | Create an order |
| GET | /api/orders/{id} | Get order details |
| POST | /api/orders/{id}/status | Update order status |
| POST | /api/riders/{id}/location | Update rider location |
| POST | /api/riders/{id}/offers/{offerId}/accept | Accept rider offer |
| GET | /api/orders/{id}/track | Track order |
| POST | /api/payments/webhook | Process payment webhook |

Authentication may be required for protected endpoints.

## Order Lifecycle

PLACED → ACCEPTED → READY → PICKED_UP → DELIVERED

Orders can also be cancelled where permitted by the application rules.

## Payment Security

The payment webhook uses HMAC-SHA256 signature verification and timestamp validation. It also prevents duplicate payment events and duplicate successful payments for an order.

## Live Tracking

The application supports Server-Sent Events (SSE) to provide order tracking updates, including order status, rider ID, and rider location.

## Deployment

A deployed version has previously been hosted on Render:

https://tomato-live-31mz.onrender.com

## Author

**Ajit Kumar**

GitHub: https://github.com/ajitkr2304

## Project Purpose

TTomato Live is a FastAPI-based food delivery backend for order management and rider dispatch.

It supports rider assignment, location updates, real-time order tracking using SSE, and secure payment webhook processing.

Built using Python, FastAPI, SQLAlchemy, SQLite, JWT authentication, and HMAC-SHA256.
