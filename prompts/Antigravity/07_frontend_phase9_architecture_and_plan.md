# Eventis Frontend Phase 9 (Architecture Inspection & Plan)

- **Conversation ID:** `5684729a-6f55-4e9d-8f82-9b070c38acde`
- **Workspace:** `file:///Users/aarohisharma/Eventis`
- **Start Time (UTC):** 2026-12-12T09:04:35Z
- **Last Recorded Time (UTC):** 2026-12-12T09:05:13Z
- **Total Transcript Steps:** 33 (1 user messages, 1 assistant responses)
- **Complete Raw JSONL Log:** [`raw_jsonl/07_frontend_phase9_architecture_and_plan.jsonl`](raw_jsonl/07_frontend_phase9_architecture_and_plan.jsonl)

> Verbatim export extracted directly from Antigravity's local `transcript_full.jsonl` log without summarizing or rewriting conversation turns.

---

## User (Step 0 — 2026-12-12T09:04:35Z)

We are beginning Phase 9 – Eventis Frontend Development.

The complete FastAPI backend is implemented, committed and pushed. Its latest full test suite has 384 passing tests.

Frontend stack required by the assessment:
- React
- Vite
- Tailwind CSS

First task: FRONTEND ARCHITECTURE INSPECTION ONLY.

Inspect:
1. The existing frontend directory and project structure.
2. Backend API routes, request schemas and response schemas.
3. Authentication and JWT behavior.
4. Event listing, search, CRUD and booking APIs.
5. Booking history, cancellation and admin seat-management APIs.
6. Existing backend CORS configuration.

Then propose a concise frontend architecture:
- Page and route structure.
- Reusable components.
- API service organization.
- Authentication state and protected routes.
- User and Admin interfaces.
- Frontend testing strategy.
- Backend integration approach.

Design direction:
A polished, modern event-booking website with attractive event cards, elegant typography, smooth animations, responsive layouts and a professional visual identity.

IMPORTANT:
- Do not modify any files.
- Do not initialize or install packages yet.
- Do not change backend code.
- Do not invent API endpoints or response fields.
- Use the actual existing backend contracts.
- Keep the plan practical and avoid unnecessary architecture complexity.

Return the proposed structure, API mapping and any integration concerns. Await approval before implementation.

---

## Assistant (Step 32 — 2026-12-12T09:05:13Z | `gemini-4-hydrogen-high`)

### 1. Inspection Findings

#### A. Existing Frontend Directory
- [frontend](file:///Users/aarohisharma/Eventis/frontend) exists and is currently **empty** (no `package.json`, source files, or configs).
- The root [.gitignore](file:///Users/aarohisharma/Eventis/.gitignore) already ignores `node_modules/`, `dist/`, `.env`, and `.env.*` (keeping `!.env.example`).

#### B. Backend Routes & Contracts
All routes are registered directly in [main.py](file:///Users/aarohisharma/Eventis/backend/app/main.py) without a version prefix:

1. **Auth** ([auth.py](file:///Users/aarohisharma/Eventis/backend/app/routes/auth.py), [user.py](file:///Users/aarohisharma/Eventis/backend/app/schemas/user.py), [auth_service.py](file:///Users/aarohisharma/Eventis/backend/app/services/auth_service.py))
   - `POST /api/auth/register` → `201 Created`
     - Body (`UserRegister`): `{ name: string (1–100, non-whitespace), email: EmailStr, password: string (8–128) }`
     - Response (`UserResponse`): `{ id, name, email, role: "User" | "Admin", created_at }` (public registration always assigns `"User"`).
     - Errors: `409` (email exists), `422` (validation).
   - `POST /api/auth/login` → `200 OK`
     - Body (`UserLogin`): `{ email: EmailStr, password: string (1–128) }` (JSON body, not form-encoded).
     - Response (`TokenResponse`): `{ access_token: string, token_type: "bearer" }`.
     - Errors: `401` (`"Invalid email or password"`).

2. **Events** ([events.py](file:///Users/aarohisharma/Eventis/backend/app/routes/events.py), [event.py](file:///Users/aarohisharma/Eventis/backend/app/schemas/event.py), [event_service.py](file:///Users/aarohisharma/Eventis/backend/app/services/event_service.py))
   - `EventResponse` shape: `{ id, event_code, name, venue, category, event_date, ticket_price, total_seats, available_seats, created_at }` (`ticket_price` is `Decimal >= 0`; dates are UTC ISO-8601).
   - `GET /api/events` (Public) → `200 OK`: `EventResponse[]` for upcoming events (`event_date > now(UTC)`), sorted by `event_date` asc, `id` asc.
   - `GET /api/events/search` (Public) → `200 OK`: `EventResponse[]` with optional query params `name`, `venue`, `category`, `start_date`, `end_date` (`YYYY-MM-DD` or ISO-8601), `min_price`, `max_price`. Errors: `422` (`InvalidEventSearchError`).
   - `POST /api/events` (Admin) → `201 Created`: Body `EventCreate` (all 8 base fields; `available_seats <= total_seats`). Errors: `401`, `403`, `409` (duplicate `event_code`), `422`.
   - `PUT /api/events/{event_id}` (Admin) → `200 OK`: Body `EventUpdate` (all 8 fields optional, non-null if supplied; enforces `available_seats + confirmed_booked_tickets <= total_seats`). Errors: `401`, `403`, `404`, `409`, `422`.
   - `DELETE /api/events/{event_id}` (Admin) → `204 No Content` (empty body). Errors: `401`, `403`, `404`, `409` (if any booking references the event).
   - `POST /api/events/{event_id}/add-seats` (Admin) → `200 OK`: Body `EventAddSeatsRequest` `{ seats: StrictInt >= 1 }`. Returns updated `EventResponse`. Errors: `401`, `403`, `404`, `422`.

3. **Bookings** ([bookings.py](file:///Users/aarohisharma/Eventis/backend/app/routes/bookings.py), [booking.py](file:///Users/aarohisharma/Eventis/backend/app/schemas/booking.py), [booking_service.py](file:///Users/aarohisharma/Eventis/backend/app/services/booking_service.py))
   - `BookingResponse` shape: `{ id, user_id, event_id, tickets, total_price, booking_date, status: "Confirmed" | "Cancelled" }`.
   - `POST /api/events/{event_id}/book` (Authenticated) → `201 Created`: Body `BookingRequest` `{ tickets: StrictInt >= 1 }`. Errors: `401`, `404` (event missing), `400` (past/started event), `409` (insufficient seats), `422`.
   - `GET /api/bookings/me` (Authenticated) → `200 OK`: `BookingResponse[]` ordered newest first (`booking_date` desc, `id` desc).
   - `POST /api/bookings/{booking_id}/cancel` (Authenticated owner) → `200 OK`: No body required; returns updated `BookingResponse` (`status: "Cancelled"`). Errors: `401`, `403` (not owner), `404`, `409` (already cancelled), `400` (event already started).

#### C. Authentication, JWT & CORS Behavior
- **JWT claims** ([security.py](file:///Users/aarohisharma/Eventis/backend/app/core/security.py), [dependencies.py](file:///Users/aarohisharma/Eventis/backend/app/core/dependencies.py)): Tokens are signed (`HS256` default, 30-min default expiry via [config.py](file:///Users/aarohisharma/Eventis/backend/app/core/config.py)) with claims `{ sub: "<lowercased email>", role: "User" | "Admin", exp: <unix timestamp> }`. On every authenticated request, `get_current_user` verifies the token and queries the DB by `sub` (email) as the source of truth; `require_admin` verifies `current_user.role == "Admin"`.
- **CORS** ([main.py](file:///Users/aarohisharma/Eventis/backend/app/main.py)): **No `CORSMiddleware` is currently configured** in FastAPI.

---

### 2. Proposed Frontend Architecture

#### A. Project Structure (`frontend/`)
```text
frontend/
├── index.html
├── package.json
├── vite.config.js                 # Dev proxy /api -> http://127.0.0.1:8000
├── tailwind.config.js / postcss.config.js
└── src/
    ├── main.jsx
    ├── App.jsx                    # Router + AuthProvider + ToastProvider
    ├── index.css                  # Tailwind directives, font imports, subtle animations
    ├── api/
    │   ├── client.js              # Fetch wrapper: baseURL, Bearer header, 204/JSON & error handling
    │   ├── authApi.js             # register, login
    │   ├── eventsApi.js           # listEvents, searchEvents, createEvent, updateEvent, deleteEvent, addSeats
    │   └── bookingsApi.js         # bookEvent, getMyBookings, cancelBooking
    ├── context/
    │   └── AuthContext.jsx        # Token persistence, JWT decode (sub/role/exp), expiry timer, logout
    ├── utils/
    │   ├── jwt.js                 # Safe base64url payload decode + expiration check
    │   ├── formatters.js          # Currency (handles string/number Decimal), UTC->local date/time
    │   └── errors.js              # Extract FastAPI `detail` (string or 422 validation array)
    ├── components/
    │   ├── layout/
    │   │   ├── Navbar.jsx         # Brand, navigation links, role-aware actions, mobile menu
    │   │   ├── Footer.jsx
    │   │   └── PageContainer.jsx
    │   ├── routing/
    │   │   ├── ProtectedRoute.jsx # Requires valid authenticated session
    │   │   └── AdminRoute.jsx     # Requires role === "Admin"
    │   ├── events/
    │   │   ├── EventCard.jsx      # Category pill, date badge, venue, price, seat progress bar
    │   │   ├── EventSearchBar.jsx # Name, venue, category, date range, price range filters + reset
    │   │   ├── BookingModal.jsx   # Ticket stepper/input, live total preview, instant booking submit
    │   │   └── SeatAvailabilityBadge.jsx
    │   ├── admin/
    │   │   ├── EventFormModal.jsx # Create & Edit event form (handles create vs partial PUT update)
    │   │   ├── AddSeatsModal.jsx  # Quick seat top-up form (`POST /add-seats`)
    │   │   └── DeleteConfirmModal.jsx
    │   └── ui/
    │       ├── Button.jsx, Input.jsx, Badge.jsx, Modal.jsx, EmptyState.jsx, SkeletonCard.jsx, Toast.jsx
    └── pages/
        ├── HomePage.jsx           # Hero + live upcoming events discovery + search/filter grid
        ├── EventDetailPage.jsx    # Full event view, capacity breakdown, inline booking card
        ├── LoginPage.jsx
        ├── RegisterPage.jsx       # Auto-redirects or guides to login after 201 creation
        ├── MyBookingsPage.jsx     # Authenticated user's Confirmed/Cancelled bookings + cancel action
        ├── AdminDashboardPage.jsx # Admin event table, metrics summary, Create/Edit/Add Seats/Delete
        └── NotFoundPage.jsx
```

#### B. Page & Route Structure
- `/` (`HomePage`) — Public. Hero showcase + search/filter bar + responsive event card grid.
- `/events/:eventId` (`EventDetailPage`) — Public view; booking CTA prompts login redirect (preserving return URL) if unauthenticated.
- `/login` (`LoginPage`) — Public (redirects away if already logged in).
- `/register` (`RegisterPage`) — Public (redirects away if already logged in).
- `/bookings` (`MyBookingsPage`) — `ProtectedRoute` (any authenticated user: `"User"` or `"Admin"`).
- `/admin` (`AdminDashboardPage`) — `AdminRoute` (only `role === "Admin"`; non-admins redirected to `/`).
- `*` (`NotFoundPage`) — Clean fallback route.

#### C. API Service Organization
- **`api/client.js`**: Thin `fetch` wrapper using relative `/api/...` paths (configurable via `VITE_API_BASE_URL` defaulting to `""` so Vite proxy works out of the box).
  - Automatically attaches `Authorization: Bearer <token>` when present.
  - Handles `204 No Content` (for `DELETE /api/events/{id}`) without calling `res.json()`.
  - Normalizes FastAPI errors (`detail` string or `422` validation `detail[]`) into a consistent `ApiError(status, message, raw)` and triggers a global `onUnauthorized` callback on `401` (outside `/api/auth/login`) to clear stale tokens.
- **`api/authApi.js`**: `register({ name, email, password })`, `login({ email, password })`.
- **`api/eventsApi.js`**:
  - `listEvents()` → `GET /api/events`
  - `searchEvents(filters)` → `GET /api/events/search` (omitting empty/blank query params)
  - `createEvent(payload)` → `POST /api/events`
  - `updateEvent(eventId, payload)` → `PUT /api/events/{eventId}`
  - `deleteEvent(eventId)` → `DELETE /api/events/{eventId}`
  - `addSeats(eventId, seats)` → `POST /api/events/{eventId}/add-seats`
- **`api/bookingsApi.js`**:
  - `bookTickets(eventId, tickets)` → `POST /api/events/{eventId}/book`
  - `getMyBookings()` → `GET /api/bookings/me`
  - `cancelBooking(bookingId)` → `POST /api/bookings/{bookingId}/cancel`

#### D. Auth State & Protected Routes
- Persist `access_token` in `localStorage` under a dedicated key (e.g. `eventis_token`), decoded via `utils/jwt.js` into `{ email: sub, role, exp }` (never trusting client-side role decoding for security—the backend remains authoritative via DB lookup).
- On initialization and before requests, check `exp * 1000 > Date.now()`; schedule an auto-logout or clear state when expired.
- `ProtectedRoute` redirects unauthenticated visitors to `/login` with `state={{ from: location }}`.
- `AdminRoute` checks `isAuthenticated && user?.role === "Admin"`; authenticated non-admins are redirected to `/` with a brief notification.

#### E. User & Admin Interfaces (Design Direction)
- **Visual Identity**: Crisp editorial/modern ticketing aesthetic—clean light canvas (`slate-50`/`white`), high-contrast ink (`slate-900`), indigo/violet primary accents, emerald/amber/rose semantic seat & status badges, subtle card hover elevation, and smooth Tailwind transitions (`transition-all duration-200`).
- **User Experience**:
  - Multi-filter search bar (`name`, `venue`, `category`, `start_date`, `end_date`, `min_price`, `max_price`) with debounced/submit querying and clear inline validation messages (e.g., if `min_price > max_price` or `start_date > end_date`).
  - Event cards displaying category tag, formatted date/time, venue, ticket price, remaining seats indicator, and quick "Book Now" / "View Details" actions.
  - Booking modal/panel with integer quantity validation (`1 <= tickets <= available_seats`), live price calculation, and immediate feedback on `409` seat conflicts (refreshing the event list).
  - My Bookings view showing status badges (`Confirmed` / `Cancelled`), booking timestamp, ticket count, total price, and a "Cancel Booking" button with confirmation for upcoming confirmed bookings.
- **Admin Experience**:
  - Summary KPI strip derived from `GET /api/events` (Upcoming Events, Total Capacity, Seats Available, Booked Seats).
  - Manageable event table with search/filter, inline seat utilization bars, and row actions: **Edit**, **+ Add Seats**, and **Delete** (gracefully surfacing `409 Conflict` when an event has existing bookings).

#### F. Frontend Testing Strategy
- **Unit & Component Tests**: **Vitest** + **React Testing Library** + `@testing-library/jest-dom` + `@testing-library/user-event`.
  - Test `jwt.js`, `formatters.js`, `errors.js`, and API client error/204/401 handling (mocking `fetch`).
  - Test `AuthContext`, `ProtectedRoute`, `AdminRoute`, `EventSearchBar`, `BookingModal` (integer validation & total calculation), `MyBookingsPage` (cancel flow), and `AdminDashboardPage` (CRUD + add-seats + 409 delete conflict handling).
- **Production Build Verification**: `npm run build` (`vite build`) to verify zero bundle/CSS issues.

#### G. Backend Integration Approach
- Configure Vite's `server.proxy` in `vite.config.js`:
  ```js
  proxy: {
    "/api": {
      target: "http://127.0.0.1:8000",
      changeOrigin: true,
    },
  }
  ```
- During local development, Vite serves the React app on `:5173` and forwards `/api/*` same-origin to FastAPI on `:8000`—avoiding CORS issues without modifying backend code.

---

### 3. Integration Concerns & Gaps Identified

1. **No Backend CORS Middleware (`main.py`)**: FastAPI has no `CORSMiddleware`. Vite's `/api` proxy resolves local development cleanly without touching backend code, **but** any deployment where the browser calls a separate backend origin directly (e.g., separate frontend/backend domains without a reverse proxy) will fail CORS preflight unless `CORSMiddleware` is added to the backend later.
2. **No `GET /api/auth/me` Endpoint & Minimal JWT Payload**: The JWT only contains `sub` (email), `role`, and `exp`—not `name` or `id`. The navbar/profile UI should display the authenticated email (`sub`) and role badge, rather than assuming a user display name is available after login/refresh.
3. **No `GET /api/events/{event_id}` Endpoint**: Direct visits or page refreshes on `/events/:eventId` cannot fetch a single event by ID. The frontend will resolve the event from `GET /api/events` (and show a clear "Event not found or no longer upcoming" state if absent).
4. **No Event Details Embedded in `BookingResponse`**: `GET /api/bookings/me` returns `event_id`, `tickets`, `total_price`, `booking_date`, and `status`, without `event.name`, `event.venue`, or `event.event_date`.
   - `MyBookingsPage` will fetch `GET /api/events` alongside `GET /api/bookings/me` and join by `event_id` to display event metadata and determine if an upcoming booking can be cancelled.
   - **Important edge case**: Because `GET /api/events` only returns *upcoming* events (`event_date > now`), bookings for **past** events will not match an entry in `GET /api/events`—the UI must gracefully fall back to `Event #<event_id>` and disable/hide cancellation for unmatched/past events.
5. **Pydantic `StrictInt` & `Decimal` Types**:
   - `POST /api/events/{id}/book` (`tickets`) and `POST /api/events/{id}/add-seats` (`seats`) require `StrictInt` (`>= 1`). Form inputs must be coerced to valid integers before serialization (`parseInt` / `Number.isInteger`).
   - `ticket_price` and `total_price` (`Decimal`) may serialize as strings in JSON; formatters must safely parse both strings and numbers.
6. **Admin Account Seeding & Ephemeral Dev JWT Secret**:
   - Public `/api/auth/register` only creates `"User"` accounts, so exercising Admin views locally requires an `"Admin"` account in the database.
   - Without `JWT_SECRET_KEY` set in the backend environment, backend restarts invalidate previously issued JWTs; our `401` interceptor will automatically clear expired/invalid tokens and prompt re-login.

---

No files were modified and no packages were installed. Please confirm if you approve this architecture so we can begin scaffolding and implementing the frontend in [frontend](file:///Users/aarohisharma/Eventis/frontend).

---
