# Market Lane — VINIX Task 03

A responsive e-commerce website with an interactive storefront, real local database persistence and a complete demo checkout flow. Original AI-assisted implementation for the VINIX Full Stack Development internship.

## Run locally

Python 3.10+ is the only requirement. From this folder run:

```bash
python server.py
```

Visit http://127.0.0.1:8000. On Windows, use `py server.py` if needed. No npm install, external service or credentials required. The server creates `market.sqlite3` automatically. Stop with Ctrl+C.

## Features and demo

1. Browse 18 seeded products across three categories, search, filter by price, sort, view product details and save favourites in your browser.
2. Add several items to your shopping bag. Change quantities, remove items and observe total changes. Cart state is saved in the browser.
3. Continue to checkout using fictional details. The server validates input, recalculates prices from the database and commits an order and stock update atomically.
4. Copy your random order reference or open Track order. Retrieve the order, cancel it and verify the stock is restored exactly once.
5. Resize the browser to check responsive layout, keyboard focus and accessible dialogs.

Product imagery is original generated photography. No third-party brand or private user data is included.

## Architecture

| File | Responsibility |
|---|---|
| index.html | Semantic storefront and dialogs |
| style.css | Responsive layouts, product grid and visual styles |
| app.js | Search, filtering, saved products, cart, asynchronous checkout and tracking |
| server.py | Python HTTP API, validation, transactional checkout and SQLite |
| products.webp | Six-tile product photography sprite |
| collection.webp | Twelve additional product images |
| test_server.py | Automated HTTP and database integration tests |

### Data design

Products store integer prices in paise and available stock. Orders have a random, private reference, total and status. Items link orders to products using foreign keys and preserve purchase-time unit prices. Checkout checks inventory inside a write transaction. Cancellation restores stock within its own transaction and prevents repeated restocking.

| Method | Route | Description |
|---|---|---|
| GET | /api/products | Browse catalog and availability |
| POST | /api/orders | Create an order from product IDs and quantities |
| POST | /api/orders/lookup | Fetch order status and items using its reference |
| POST | /api/orders/cancel | Cancel a placed order and restore inventory |

## Test

```bash
python -m unittest -v
```

Catalog seeding adds missing products to existing databases without resetting inventory or orders. Tests cover asset routes, persistent orders, server-calculated prices, input validation, transaction rollback, duplicate cart items, concurrency and one-time cancellation. Tests use temporary SQLite files rather than real records.

## Scope

Learning demonstration running on localhost. It uses synthetic products and simulated orders, without real payments, account authentication, shipping or production security. Use fictional contact information. Before a public deployment, add real user authentication/authorization, HTTPS, secure production WSGI/ASGI hosting, rate limits and privacy controls. The repository contains no database or secrets.
