
# Tomato Live 🍅

### Food Order Dispatch and Live Tracking Backend

Tomato Live is a backend application built using FastAPI and Python. It helps manage food orders, riders, restaurants, automatic rider assignment, and order tracking.

## Features

- Customer registration and login
- JWT-based customer authentication
- Restaurant management
- Rider management
- Food order creation
- Idempotent order creation using Idempotency-Key
- Manual rider assignment
- Automatic rider assignment
- Order status management
- Rider location updates
- Rider online/offline status
- Order-wise rider tracking
- REST API documentation using Swagger

## Technology Stack

- Python
- FastAPI
- SQLAlchemy
- SQLite
- JWT Authentication
- Passlib
- Uvicorn

## Project Structure

```text
Tomato Live/
│
├── app/
│   ├── __init__.py
│   ├── database.py
│   ├── main.py
│   ├── models.py
│   └── schemas.py
│
├── requirements.txt
├── .gitignore
└── README.md
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/ajitkr2304/Tomato-live.git
cd Tomato-live
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate virtual environment

Windows:

```powershell
.\venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure JWT Secret

PowerShell:

```powershell
$env:SECRET_KEY="replace_with_a_long_random_secret"
```

### 6. Run the application

```bash
uvicorn app.main:app --reload
```

## API Documentation

After starting the server, open:

http://127.0.0.1:8000/docs

## Main API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | /api/customers/register | Register customer |
| POST | /api/customers/login | Customer login |
| POST | /api/restaurants | Create restaurant |
| GET | /api/restaurants | List restaurants |
| POST | /api/riders | Create rider |
| GET | /api/riders | List riders |
| POST | /api/orders | Create order |
| GET | /api/orders/{order_id} | Get order |
| POST | /api/orders/{order_id}/auto-assign-rider | Automatic rider assignment |
| POST | /api/orders/{order_id}/status | Update order status |
| POST | /api/riders/{rider_id}/location | Update rider location |
| GET | /api/orders/{order_id}/track | Track order |

## Order Lifecycle

PLACED → ACCEPTED → READY → PICKED_UP → DELIVERED

## Project Objective

The objective of Tomato Live is to develop a backend system for food delivery operations with order management, rider allocation, and delivery tracking.

## Developer

Ajit Kumar

GitHub: https://github.com/ajitkr2304
