<p align="center">
  <img src="frontend/public/images/eventis-logo.png" alt="Eventis — Discover · Book · Enjoy" width="260" />
</p>

# Eventis

**Eventis** is a full-stack, role-based **Event Ticket Booking System** built with **FastAPI**, **SQLAlchemy**, **SQLite**, **React**, **Vite**, and **Tailwind CSS**. It allows guests to register and sign in as standard attendees, browse and filter upcoming events, book tickets with atomic seat enforcement, and manage or cancel bookings, while providing a protected administrator dashboard for event lifecycle and seat-capacity management.

---

## Table of Contents

1. [Project Overview and Purpose](#project-overview-and-purpose)
2. [Key Features](#key-features)
3. [User Functionality](#user-functionality)
4. [Admin Functionality](#admin-functionality)
5. [Technology Stack](#technology-stack)
6. [Project Architecture](#project-architecture)
7. [Folder Structure](#folder-structure)
8. [Prerequisites](#prerequisites)
9. [Installation and Setup Instructions](#installation-and-setup-instructions)
10. [Environment Variable Configuration](#environment-variable-configuration)
11. [Running the Backend and Frontend](#running-the-backend-and-frontend)
12. [API Documentation](#api-documentation)
13. [Database Information](#database-information)
14. [Testing Instructions](#testing-instructions)
15. [Future Improvements](#future-improvements)
16. [License](#license)

---

## Project Overview and Purpose

Eventis implements a clean, test-driven event ticketing platform with strict separation between public attendee workflows and privileged administrative operations:

- **Security-first authentication & authorization:** Passwords are hashed using PBKDF2-HMAC-SHA256 (`600,000` iterations with per-user 16-byte random salts), sessions are authenticated with signed HS256 JWT bearer tokens, and every protected endpoint verifies user identity and role against the authoritative database record rather than trusting client-side claims alone.
- **Single owner-controlled Admin model:** Public registration always assigns the `User` role and cannot create or elevate privileges. Administrator access is provisioned exclusively via a local CLI script (`backend/scripts/create_admin.py`) enforcing a single-Admin invariant.
- **Atomic seat & pricing integrity:** Ticket reservations and cancellations execute within database transactions, reject overbooking or past-event bookings, store two-decimal INR price snapshots at purchase time, and restore seats upon eligible cancellations.

---

## Key Features

- **Login-First Role-Based SPA:** Dedicated React Router entry routing (`/login`, `/register`) that redirects authenticated `User` accounts to `/dashboard` and authenticated `Admin` accounts to `/admin`.
- **Single-Page Navigation & Protected Guards:** `ProtectedRoute` and `AdminRoute` enforce authentication, JWT expiration handling, global `401` session cleanup, and role-specific views (`403` access denied screens without logging out valid users).
- **Upcoming Events Discovery & Multi-Criteria Filtering:** Real-time filtering by event name, venue, category, date range, and INR (`₹`) price bounds sorted chronologically.
- **Transactional Ticket Booking & Snapshotting:** Enforces integer ticket quantities (`>= 1`), prevents booking past or sold-out events, deducts seats atomically, and persists booking totals.
- **Booking History & Seat-Restoring Cancellations:** Users view only their own bookings and can cancel confirmed future bookings before event start time to automatically restore seats.
- **Admin Event Lifecycle & Seat Expansion:** Administrators can create, edit, delete (when free of booking conflicts), and expand seat capacity for events with full validation.
- **Indian Rupee (`₹` / `INR`) Formatting:** Locale-aware `en-IN` currency formatting across event cards, price filters, booking summaries, booking history, and admin forms.
- **Accessible, Responsive UI:** Built with Tailwind CSS v4 using the Eventis brand palette (`#E65747`, `#F5C46B`, `#FAEB95`, `#90DCCA`), skip-to-content link, keyboard-accessible mobile menu, and `aria-invalid`/`aria-describedby` form validation.

---

## User Functionality

- **Account Registration & Sign In:**
  - Visitors register via `/register` (minimum 8-character password, trimmed non-empty name, normalized lowercase email, duplicate-email `409` handling) and are redirected to `/login`.
  - Signing in via `/login` stores the JWT and navigates standard users to `/dashboard`.
- **Browse & Search Upcoming Events (`/dashboard`):**
  - Displays upcoming events sorted by start date/time with event code, category, venue, schedule, INR ticket price, and live available/total seat counts.
  - Supports combined search and filtering by `name`, `venue`, `category`, `start_date`, `end_date`, `min_price`, and `max_price`, with date/price range validation and filter reset.
- **Event Details & Ticket Booking (`/events/:eventId`):**
  - Displays full event metadata and availability status (Upcoming, Sold Out, or Past Event).
  - Provides whole-number quantity selection (`+` / `−` stepper and direct numeric input bounded by `available_seats`), disables booking for sold-out or started events, and displays backend-confirmed booking totals (`CONFIRMED`).
- **My Bookings & Cancellation (`/my-bookings`):**
  - Lists only the authenticated user's bookings with event reference, ticket count, stored total price snapshot, booking timestamp, and `Confirmed` / `Cancelled` badges.
  - Allows cancellation (`POST /api/bookings/{booking_id}/cancel`) only for `Confirmed` bookings prior to the event start time, immediately refreshing availability and status.

---

## Admin Functionality

Accessible exclusively to authenticated accounts holding `UserRole.ADMIN` at `/admin`:

- **Create Events (`POST /api/events`):**
  - Requires unique `event_code`, `name`, `venue`, `category`, future/scheduled `event_date`, non-negative `ticket_price`, `total_seats`, and `available_seats` (`<= total_seats`).
  - Handles duplicate event-code conflicts (`409 Conflict`) and field validation errors (`422`).
- **View & Refresh Upcoming Events (`GET /api/events`):**
  - Lists upcoming events with pricing, seat usage (`available_seats / total_seats`), and quick navigation to event details (`/events/:eventId`).
- **Edit Events (`PUT /api/events/{event_id}`):**
  - Loads existing event details into the editor with explicit editing context and `Cancel Edit` control.
  - Validates seat capacity constraints against existing confirmed bookings and rejects duplicate event codes.
- **Add Seats (`POST /api/events/{event_id}/add-seats`):**
  - Accepts positive integer seat increments (`>= 1`) per event and increases both `total_seats` and `available_seats` without altering confirmed bookings.
- **Delete Events (`DELETE /api/events/{event_id}`):**
  - Provides explicit delete confirmation and surfaces backend conflict protection (`409 Conflict`) when an event has existing bookings.

---

## Technology Stack

### Backend
- **Framework:** FastAPI
- **ASGI Server:** Uvicorn
- **ORM & Database:** SQLAlchemy + SQLite (`backend/eventis.db`)
- **Validation & Serialization:** Pydantic v2 (`email-validator`)
- **Authentication & Cryptography:** `PyJWT` (`HS256`/`HS384`/`HS512`) + Python standard library `hashlib.pbkdf2_hmac` (`sha256`, 600,000 iterations)
- **Testing:** `pytest`, `httpx` (`fastapi.testclient.TestClient`)

### Frontend
- **UI Library:** React `19.3.1` (`react`, `react-dom`)
- **Routing:** React Router `7.18.7` (`react-router-dom`)
- **Build Tool & Dev Server:** Vite `8.4.2` (`@vitejs/plugin-react`)
- **Styling:** Tailwind CSS `4.3.5` (`@tailwindcss/vite`)
- **Testing:** Vitest `5.1.2`, `@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom`, `jsdom`

---

## Project Architecture

Eventis follows a layered **backend + SPA frontend** architecture:

```
┌──────────────────────────────────────────────────────────┐
│                  React + Vite SPA (5173)                 │
│  Pages -> AuthContext -> api/client.js -> Vite /api Proxy│
└────────────────────────────┬─────────────────────────────┘
                             │ HTTP/JSON + Bearer JWT
┌────────────────────────────▼─────────────────────────────┐
│                   FastAPI Backend (8000)                 │
│  Routes (/api/auth, /api/events, /api/bookings)          │
│     │                                                    │
│     ▼                                                    │
│  Services (auth_service, event_service, booking_service) │
│     │                                                    │
│     ▼                                                    │
│  Repositories (user_repository, event_repository,        │
│                booking_repository)                       │
│     │                                                    │
│     ▼                                                    │
│  SQLAlchemy ORM -> SQLite (PRAGMA foreign_keys=ON)       │
└──────────────────────────────────────────────────────────┘
```

- **Backend Layers (`backend/app/`):**
  - `routes/`: HTTP request parsing, status-code mapping, and dependency injection (`get_db`, `get_current_user`, `require_admin`).
  - `services/`: Business rules, transactional locking/atomicity, UTC datetime normalization, and domain exceptions.
  - `repositories/`: Data access helpers isolated over SQLAlchemy `Session`.
  - `models/` & `schemas/`: SQLAlchemy ORM tables with database `CheckConstraint` invariants and Pydantic input/output schemas.
- **Frontend Layers (`frontend/src/`):**
  - `context/AuthContext.jsx`: JWT persistence (`localStorage`), expiration timers, and global `eventis:unauthorized` handling.
  - `api/client.js`: Centralized `fetch` wrapper attaching `Authorization: Bearer <token>`, parsing FastAPI `detail` errors, handling `204 No Content`, and dispatching unauthorized events on authenticated `401` responses.
  - `components/` & `pages/`: Role-aware routing (`ProtectedRoute`, `AdminRoute`), shared navigation shell (`Layout`), and feature pages.

---

## Folder Structure

```text
Eventis/
├── backend/
│   ├── app/
│   │   ├── core/
│   │   │   ├── config.py              # Environment configuration & JWT settings
│   │   │   ├── dependencies.py        # get_current_user & require_admin DB auth checks
│   │   │   └── security.py            # PBKDF2 hashing & PyJWT encode/verify
│   │   ├── database/
│   │   │   ├── base.py                # SQLAlchemy declarative Base
│   │   │   ├── connection.py          # Engine creation & SQLite PRAGMA foreign_keys=ON
│   │   │   └── session.py             # SessionLocal & get_db dependency
│   │   ├── models/
│   │   │   ├── user.py                # User model & UserRole enum ("User", "Admin")
│   │   │   ├── event.py               # Event model & seat/price check constraints
│   │   │   └── booking.py             # Booking model & BookingStatus enum
│   │   ├── repositories/              # user, event, booking data-access modules
│   │   ├── routes/                    # auth, events, bookings FastAPI routers
│   │   ├── schemas/                   # Pydantic request/response schemas
│   │   ├── services/                  # auth, event, booking business logic
│   │   └── main.py                    # FastAPI application entrypoint
│   ├── scripts/
│   │   └── create_admin.py            # Owner-only CLI to provision/promote single Admin
│   ├── tests/
│   │   ├── unit/                      # Model, config, DB, security, schema tests
│   │   └── integration/               # Auth, CRUD, search, booking, E2E workflow tests
│   ├── .env.example                   # Example backend environment configuration
│   └── requirements.txt               # Python dependencies
├── frontend/
│   ├── public/
│   │   ├── favicon.png
│   │   └── images/eventis-logo.png
│   ├── src/
│   │   ├── api/
│   │   │   ├── client.js              # authApi, eventsApi, bookingsApi
│   │   │   └── __tests__/
│   │   ├── components/
│   │   │   ├── AdminRoute.jsx         # Admin-only guard with 403 UI
│   │   │   ├── AlertBanner.jsx
│   │   │   ├── EventVisuals.jsx
│   │   │   ├── Layout.jsx             # Shared header, mobile nav, main landmark, footer
│   │   │   ├── PasswordField.jsx
│   │   │   └── ProtectedRoute.jsx     # Authenticated & role-restricted guard
│   │   ├── context/
│   │   │   ├── AuthContext.jsx
│   │   │   └── __tests__/
│   │   ├── pages/
│   │   │   ├── AdminDashboardPage.jsx
│   │   │   ├── EventDetailsPage.jsx
│   │   │   ├── EventsPage.jsx
│   │   │   ├── LoginPage.jsx
│   │   │   ├── MyBookingsPage.jsx
│   │   │   ├── RegisterPage.jsx
│   │   │   ├── WelcomePage.jsx
│   │   │   └── __tests__/             # Vitest page & workflow integration suites
│   │   ├── test/setup.js
│   │   ├── utils/
│   │   │   ├── formatters.js          # INR (₹) formatter & date/ticket parsers
│   │   │   ├── jwt.js                 # Token storage & client-side claim decoding
│   │   │   └── __tests__/
│   │   ├── App.jsx
│   │   ├── index.css                  # Tailwind v4 theme & brand palette
│   │   └── main.jsx
│   ├── index.html
│   ├── package.json
│   └── vite.config.js                 # Vite dev proxy (/api -> 127.0.0.1:8000) & Vitest config
├── prompts/                           # AI prompt & Antigravity conversation documentation
├── .gitignore
└── README.md
```

---

## Prerequisites

- **Python** `3.9+` (developed on Python `3.9.6`)
- **Node.js** & **npm** (developed on Node `v24.18.0`, npm `11.16.0`)
- **Git**

---

## Installation and Setup Instructions

### 1. Clone the Repository

```bash
git clone https://github.com/aarohi2004sharma-dev/Eventis.git
cd Eventis
```

### 2. Backend Setup

Create a Python virtual environment inside `backend/`, activate it, and install dependencies:

```bash
cd backend
python3 -m venv venv
source venv/bin/activate        # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Create a local environment file from `.env.example` (never commit `.env`):

```bash
cp .env.example .env
```

Initialize the SQLite database tables (`backend/eventis.db`):

```bash
python -c "from app.database.base import Base; from app.database.connection import engine; from app.models import user, event, booking; Base.metadata.create_all(bind=engine)"
```

*(Optional — Owner Only)* Provision the single Admin account (`admin@gmail.com`) locally using `backend/scripts/create_admin.py` (reads `EVENTIS_ADMIN_PASSWORD` from environment / `backend/.env`, `--password`, or an interactive terminal prompt):

```bash
python scripts/create_admin.py
```

Available flags on `scripts/create_admin.py`:
- `--name`: Set display name when creating the Admin account for the first time.
- `--password`: Provide password explicitly instead of reading `.env` or interactive prompt.
- `--promote`: Promote an existing `admin@gmail.com` User account to `Admin` while preserving its password.
- `--reset-password`: Explicitly update the Admin password.

Return to the repository root:

```bash
cd ..
```

### 3. Frontend Setup

```bash
cd frontend
npm install
cd ..
```

---

## Environment Variable Configuration

Backend settings are loaded by `backend/app/core/config.py`. See `backend/.env.example`:

| Variable | Default | Description |
|---|---|---|
| `APP_NAME` | `Eventis` | Application display name |
| `ENVIRONMENT` | `development` | Runtime environment (`development`, `production`, etc.) |
| `DATABASE_URL` | `sqlite:///./eventis.db` | SQLAlchemy database connection URL |
| `JWT_SECRET_KEY` | Ephemeral per-process dev secret if unset | **Required** non-empty secret when `ENVIRONMENT=production`; generate a strong random secret for persistent sessions |
| `JWT_ALGORITHM` | `HS256` | Allowed values: `HS256`, `HS384`, `HS512` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Positive integer lifetime (in minutes) for issued JWT access tokens |
| `EVENTIS_ADMIN_PASSWORD` | — | Optional local password used only by `backend/scripts/create_admin.py` during owner Admin provisioning |

> **Security Note:** Never commit `.env` files, real secrets, tokens, or plaintext passwords. In `development`, leaving `JWT_SECRET_KEY` unset generates a temporary in-memory key per process, so tokens invalidate when Uvicorn restarts unless `JWT_SECRET_KEY` is set in the shell environment before launching Uvicorn.

---

## Running the Backend and Frontend

Run the backend and frontend in separate terminals.

### Start the FastAPI Backend (Port `8000`)

From the `backend/` directory (so `sqlite:///./eventis.db` resolves consistently):

```bash
cd backend
source venv/bin/activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Once running, FastAPI's interactive OpenAPI documentation is available at:
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

### Start the React + Vite Frontend (Port `5173`)

From the `frontend/` directory:

```bash
cd frontend
npm run dev
```

Vite serves the app at `http://localhost:5173` and proxies all `/api/*` requests to `http://127.0.0.1:8000` (configured in `frontend/vite.config.js`).

### Production Frontend Build

```bash
npm run build --prefix frontend
npm run preview --prefix frontend
```

---

## API Documentation

All endpoints are prefixed with `/api`. Protected endpoints require an `Authorization: Bearer <token>` header.

### Authentication (`/api/auth`)

| Method | Endpoint | Access | Request Body | Success Status | Description |
|---|---|---|---|---|---|
| `POST` | `/api/auth/register` | Public | `{ name, email, password }` | `201 Created` | Registers a new account (always assigned role `User`). Rejects duplicate emails with `409 Conflict`. |
| `POST` | `/api/auth/login` | Public | `{ email, password }` | `200 OK` | Authenticates credentials and returns `{ access_token, token_type: "bearer" }`. Returns `401` on invalid credentials. |

### Events (`/api/events`)

| Method | Endpoint | Access | Request Body / Query Params | Success Status | Description |
|---|---|---|---|---|---|
| `GET` | `/api/events` | Public | — | `200 OK` | Lists upcoming events sorted by `event_date` ascending. |
| `GET` | `/api/events/search` | Public | Query: `name`, `venue`, `category`, `start_date`, `end_date`, `min_price`, `max_price` | `200 OK` | Filters upcoming events chronologically. Rejects invalid date/price ranges with `422`. |
| `POST` | `/api/events` | Admin | `{ event_code, name, venue, category, event_date, ticket_price, total_seats, available_seats }` | `201 Created` | Creates a new event. Rejects duplicate `event_code` with `409 Conflict`. |
| `PUT` | `/api/events/{event_id}` | Admin | Partial/full event fields (`EventUpdate`) | `200 OK` | Updates an event while preserving booking seat constraints (`404` / `409` / `422`). |
| `DELETE` | `/api/events/{event_id}` | Admin | — | `204 No Content` | Deletes an event. Returns `409 Conflict` if bookings exist for that event. |
| `POST` | `/api/events/{event_id}/add-seats` | Admin | `{ seats }` (`int >= 1`) | `200 OK` | Increments both `total_seats` and `available_seats` by `seats`. |

### Bookings (`/api/events/...` & `/api/bookings/...`)

| Method | Endpoint | Access | Request Body | Success Status | Description |
|---|---|---|---|---|---|
| `POST` | `/api/events/{event_id}/book` | Authenticated User | `{ tickets }` (`int >= 1`) | `201 Created` | Books tickets atomically, snapshots `total_price`, and decrements `available_seats`. Returns `400` for past events, `409` for insufficient seats, `422` for invalid quantities. |
| `GET` | `/api/bookings/me` | Authenticated User | — | `200 OK` | Returns only the current user's bookings. |
| `POST` | `/api/bookings/{booking_id}/cancel` | Booking Owner | — | `200 OK` | Cancels a confirmed booking before the event start time and restores seats. Returns `403` for non-owners, `409` if already cancelled, `400` if past event start. |

---

## Database Information

Eventis uses **SQLite** with SQLAlchemy ORM (`PRAGMA foreign_keys=ON` enabled on every connection). Local `.db` files are ignored by `.gitignore`.

### Tables & Relationships

1. **`users`**
   - `id` (`Integer`, PK)
   - `name` (`String(100)`, not null)
   - `email` (`String(255)`, unique, indexed, not null)
   - `hashed_password` (`String(255)`, PBKDF2-HMAC-SHA256 hash, not null)
   - `role` (`Enum("User", "Admin")`, default `"User"`, not null)
   - `created_at` (`DateTime(timezone=True)`, UTC)
2. **`events`**
   - `id` (`Integer`, PK)
   - `event_code` (`String(50)`, unique, indexed, not null)
   - `name` (`String(200)`), `venue` (`String(200)`), `category` (`String(100)`)
   - `event_date` (`DateTime(timezone=True)`, stored normalized in UTC)
   - `ticket_price` (`Numeric(10, 2)`, check `ticket_price >= 0`)
   - `total_seats` (`Integer`, check `total_seats >= 0`)
   - `available_seats` (`Integer`, checks `available_seats >= 0` and `available_seats <= total_seats`)
   - `created_at` (`DateTime(timezone=True)`, UTC)
3. **`bookings`**
   - `id` (`Integer`, PK)
   - `user_id` (`Integer`, FK -> `users.id`, indexed, not null)
   - `event_id` (`Integer`, FK -> `events.id`, indexed, not null)
   - `tickets` (`Integer`, check `tickets > 0`)
   - `total_price` (`Numeric(10, 2)`, check `total_price >= 0`)
   - `booking_date` (`DateTime(timezone=True)`, UTC)
   - `status` (`Enum("Confirmed", "Cancelled")`, default `"Confirmed"`, not null)

---

## Testing Instructions

All automated tests run cleanly without modifying your local `backend/eventis.db` (backend tests use isolated temporary SQLite databases via Pytest fixtures; frontend tests use Vitest + React Testing Library in `jsdom`).

### Backend Tests (Pytest)

From the repository root:

```bash
./backend/venv/bin/pytest backend/tests -q
```

Verified result: **391 passed**.

### Frontend Tests (Vitest)

```bash
npm test --prefix frontend
```

Verified result: **16 test files passed, 80 tests passed**.

To run Vitest in watch mode during development:

```bash
npm run test:watch --prefix frontend
```

---

## Future Improvements

- Add database migrations (e.g., Alembic) and automatic schema initialization / health-check endpoints for zero-step deployments.
- Add pagination and sorting options on the `/api/events` and `/api/bookings/me` endpoints for larger event catalogs.
- Support optional email/ticket receipt confirmation notifications or downloadable booking summaries.
- Add automated end-to-end browser tests (e.g., Playwright) running against a live FastAPI + Vite stack alongside existing Vitest and Pytest suites.

---

## License

No `LICENSE` file is currently present in this repository. All rights remain with the repository author unless a license is explicitly added later.
