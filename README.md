# Gather & Grain Restaurant Management System

A restaurant ordering and administration app with a Django REST Framework API
and a React/Vite single-page frontend. Customers browse available food, manage
a server-priced cart, place orders, generate bills, and make simulated payments.
Admins manage the menu, tables, customers, and orders, and review payments,
dashboard metrics, and sales reports.

## Features

- Token-based authentication with customer/admin roles and protected API access.
- Public menu and food detail pages; admin category and food management with
  image uploads and availability controls.
- Customer-owned cart, server-calculated totals, checkout, order history, and
  immutable item/price snapshots.
- Admin-managed restaurant tables, customer accounts, and order statuses.
- Bills generated from order snapshots and simulated cash, card, and mobile
  banking payments.
- Admin dashboard and date-range reports. **Sales = Paid payments of
  non-cancelled orders.**
- Responsive React pages with horizontal role-specific navigation; there is no
  left sidebar.

## Roles

| Role | Capabilities |
| --- | --- |
| Public | Register and sign in; browse available menu items and categories |
| Customer | Manage own profile/cart/orders/bills/payments; only access own records |
| Admin | Manage categories, foods, tables, customers, and orders; view all payments, bills, dashboard, and reports |

The API enforces permissions independently of frontend route guards. Passwords
are hashed and never returned. Financial values are calculated on the backend
with decimal arithmetic; client-supplied prices and totals are not trusted.

## Technology

- **Backend:** Python, Django, Django REST Framework, token authentication,
  SQLite by default, Pillow for food images.
- **Frontend:** React, React Router, Vite, Axios, Recharts.
- **Quality checks:** ESLint, Vitest, React Testing Library, Django tests.

## Prerequisites

- Python 3.10 or newer and pip.
- Node.js 20 or newer and npm.
- PowerShell on Windows (commands below use PowerShell syntax).
- Network access for installing dependencies. The optional `seed_demo` command
  also downloads its sample menu images from Unsplash.

## Environment variables

Copy the tracked examples; never put actual secrets in source control:

```powershell
Copy-Item .env.example .env
Copy-Item frontend\.env.example frontend\.env
```

Replace the placeholder `DJANGO_SECRET_KEY` in the local root `.env` with a
unique random value before starting Django. The `.env` files are local-only.
The checked-in examples contain placeholders and blank demo passwords only.

| Variable | Used by | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Backend | Required Django secret; use a unique secret and never commit it |
| `DJANGO_DEBUG` | Backend | `1` enables local debug behavior; keep disabled in production |
| `DJANGO_ALLOWED_HOSTS` | Backend | Comma-separated Django hostnames; defaults to localhost |
| `CORS_ALLOWED_ORIGINS` | Backend | Comma-separated frontend origins; defaults to localhost Vite URLs |
| `VITE_API_URL` | Frontend | API base URL including `/api/`; defaults to `http://127.0.0.1:8000/api/` |
| `SEED_ADMIN_EMAIL` | Demo command | Local demo administrator email; example uses `demo-admin@example.test` |
| `SEED_ADMIN_PASSWORD` | Demo command | Required local demo admin password; blank in `.env.example` |
| `SEED_CUSTOMER_EMAIL` | Seed commands | Demo customer email; defaults to `testcustomer@example.com` |
| `SEED_CUSTOMER_PASSWORD` | Demo command | Required local demo customer password; blank in `.env.example` |

The demo passwords are read only from environment variables / the ignored local
`.env`; the seeder does not print or replace passwords on existing accounts.
Do not use demo accounts or `DJANGO_DEBUG=1` in a deployed environment.

## Backend setup

From the project root in PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Set-Location backend
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

`createsuperuser` prompts for an administrator email and password. The custom
user model uses email instead of a username. The local SQLite database is
`backend/db.sqlite3`; uploaded food images are stored under `backend/media/`.
When models change, create migrations with `python manage.py makemigrations`,
then apply them with `python manage.py migrate`.

The API root is `http://127.0.0.1:8000/api/`. Authenticated requests use
`Authorization: Token <token>`. Login tokens are tab-scoped in the frontend and
expire after 24 hours; logout revokes the token.

## Frontend setup

In a second PowerShell terminal:

```powershell
Set-Location "D:\Restaurant Management System\frontend"
npm ci
npm run dev
```

Vite serves the app at `http://localhost:5173`. Set `VITE_API_URL` in
`frontend/.env` to change the API host.

## API overview

All paths below are prefixed with `/api`. Unless noted otherwise, protected
endpoints require a valid token. List endpoints use pagination where applicable.

| Method | Endpoint | Access | Purpose |
| --- | --- | --- | --- |
| `POST` | `/register/` | Public | Register a Customer |
| `POST` | `/login/` | Public | Authenticate with email/password; return token and safe profile |
| `POST` | `/logout/` | Authenticated | Revoke current token |
| `GET` | `/profile/` | Authenticated | Get own safe profile |
| `GET` | `/admin/access-check/` | Admin | Admin permission check |
| `GET` | `/customer/access-check/` | Customer | Customer permission check |
| `GET`, `POST` | `/categories/` | Public read; Admin writes | Browse or create categories |
| `GET`, `PUT`, `PATCH`, `DELETE` | `/categories/<id>/` | Admin | Read, update, or delete a category |
| `GET`, `POST` | `/foods/` | Public read; Admin writes | List available foods or create a food |
| `GET`, `PUT`, `PATCH`, `DELETE` | `/foods/<id>/` | Public read for available food; Admin manages all | Read or manage a food |
| `PATCH` | `/foods/<id>/availability/` | Admin | Change food availability |
| `GET`, `POST` | `/tables/` | Admin | List or create restaurant tables |
| `GET` | `/tables/available/` | Customer | List tables currently available for checkout |
| `GET`, `PUT`, `PATCH`, `DELETE` | `/tables/<id>/` | Admin | Read, update, or delete a table |
| `PATCH` | `/tables/<id>/status/` | Admin | Change table status |
| `GET` | `/admin/customers/` | Admin | Search/order/paginate customers with order and paid totals |
| `GET`, `PATCH` | `/admin/customers/<id>/` | Admin | Read details/recent orders or update safe profile/account fields |
| `GET` | `/cart/` | Customer | Get own cart |
| `POST` | `/cart/add/` | Customer | Add `{ "food_id": id, "quantity": n }` to own cart |
| `PATCH`, `DELETE` | `/cart/items/<id>/` | Customer | Change quantity or remove an owned cart item |
| `DELETE` | `/cart/clear/` | Customer | Clear own cart |
| | `GET`, `POST` | `/orders/` | Customer | List own orders or place an order from the server cart with a selected `table_id` |
| `GET` | `/orders/<id>/` | Customer; owner only | Read own order details |
| `GET` | `/admin/orders/` | Admin | Search/filter orders and view statistics |
| `GET` | `/admin/orders/<id>/` | Admin | Read order details |
| `PATCH` | `/admin/orders/<id>/status/` | Admin | Change order status |
| `POST` | `/billing/orders/<order_id>/generate/` | Customer; owner only | Generate or retrieve the bill for an order |
| `GET` | `/billing/<id>/` | Customer; owner only | Read own bill |
| `GET` | `/admin/billing/<id>/` | Admin | Read any bill |
| `GET`, `POST` | `/payments/` | Customer | List own payments or create a simulated payment |
| `GET` | `/payments/history/` | Customer | Paginated own payment history |
| `GET` | `/payments/<id>/` | Customer; owner only | Read own payment |
| `GET` | `/admin/payments/` | Admin | Search/filter payments and view payment statistics |
| `GET` | `/admin/payments/<id>/` | Admin | Read payment details |
| `GET` | `/dashboard/` | Admin | Dashboard metrics and charts |
| `GET` | `/dashboard/reports/` | Admin | Sales report metrics and chart data |

Admin customer list accepts `search`, `ordering`, and `page`; ordering supports
date joined, email, first name, total orders, and total paid amount. The customer
PATCH endpoint accepts safe fields only; role and password cannot be changed.
Admin order filters include `search`, `status`, `date_from`, and `date_to`.
Admin payment filters include `search`, `payment_method`, `status`, `date_from`,
and `date_to`. Dashboard/report `period` values are `7days`, `30days`, `90days`,
and `this_year`.

Bill totals are calculated from saved order-item prices. Payment methods are
demonstration flows only: a successful request creates a paid payment record;
there is no external payment gateway. `POST /payments/` accepts a bill or order
identifier and `payment_method` (`cash`, `card`, or `mobile_banking`). Cancelled
orders cannot be billed or paid. Sales are **Paid payments of non-cancelled
orders**.

Each order references a restaurant table with a protected foreign key.
Historical orders remain valid with no table assigned, while new customer order
requests must provide an available `table_id`. The backend rechecks and claims
the table inside the same transaction that creates the order; occupied or
reserved tables are rejected. A table stays occupied while an order is active
and becomes available when an admin changes the order to `completed` or
`cancelled`. A database constraint prevents more than one active order from
being assigned to a table. Table numbers are unique without regard to case.

## Demo data

For a complete local demo, set non-empty values for
`SEED_ADMIN_PASSWORD` and `SEED_CUSTOMER_PASSWORD` in the ignored root `.env`.
The `.env.example` provides non-secret sample email addresses and leaves both
password values blank. With `DJANGO_DEBUG=1`, run from `backend/`:

```powershell
python manage.py seed_demo
```

This idempotently creates the demo admin, sample customer, categories, tables,
and foods. Existing accounts/passwords and existing menu/table records are left
unchanged. The command uses the existing Unsplash image seeder, so it requires
network access. For an offline/local-image workflow, run
`python manage.py seed_data --food-images-dir <path>` instead; supply local
supported image files named with the stems reported by the command. Do not run
demo seed commands in production.

## Tests and verification

Run these commands from the indicated directories:

```powershell
# Backend, from backend/
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
python manage.py test

# Frontend, from frontend/
npm run lint
npm run test
npm run build
```

Vitest uses jsdom and React Testing Library for component tests. ESLint checks
React and Hooks rules across the frontend source.

## Screenshots

Screenshots are not bundled yet. When captured, place them in
`docs/screenshots/` and add them here with descriptive alt text. Suggested
screenshots: customer menu, checkout/order summary, bill/payment result, admin
dashboard, customer management, and sales reports. Do not include real customer
data, access tokens, or credentials in screenshots.

## Manual browser checklist

### Customer journey

1. Register a customer, sign in, and refresh a protected page to verify session
   restoration.
2. Browse the menu, search/filter, open a food detail page, and add an available
   item to the cart.
3. Change quantity or remove the item; verify cart totals and badge counts.
4. Proceed to checkout, confirm backend-provided item prices/totals, and place
   the order. Verify the cart is cleared and order details are shown.
5. Generate the order bill, confirm the totals, and complete a simulated cash,
   card, or mobile-banking payment.
6. Review the order, bill, payment result, and payment history. Confirm another
   customer cannot read those records.

### Admin journey

1. Sign in with an admin account and verify the dashboard metrics/charts load.
2. Create/edit categories and foods, upload an image, and toggle food
   availability.
3. Create/edit tables and update table status.
4. Search the customer directory, inspect customer details/recent orders, and
   activate/deactivate a customer.
5. Search/filter orders, inspect details, and update an order status.
6. Review payment records and details, then inspect sales reports and period
   filters.
7. Verify a customer cannot access admin pages or admin APIs, and an admin
   cannot access customer-only operations.
