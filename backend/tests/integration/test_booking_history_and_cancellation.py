import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import sys
from typing import Optional

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.security import create_access_token, hash_password
from app.database.session import create_session_factory, get_db
from app.main import app
from app.models.booking import Booking, BookingStatus
from app.models.event import Event
from app.models.user import User, UserRole
from app.repositories import user_repository

MY_BOOKINGS_URL = "/api/bookings/me"


def _cancel_url(booking_id: int) -> str:
    """Return the booking cancellation endpoint URL for the given booking ID."""
    return f"/api/bookings/{booking_id}/cancel"


def _book_url(event_id: int) -> str:
    """Return the ticket booking endpoint URL for the given event ID."""
    return f"/api/events/{event_id}/book"


def _create_db_user(
    db_session,
    *,
    name: str,
    email: str,
    password: str = "StrongPassword123",
    role: UserRole = UserRole.USER,
) -> User:
    """Create a User or Admin directly in the test database."""
    return user_repository.create_user(
        db_session,
        name=name,
        email=email,
        hashed_password=hash_password(password),
        role=role,
    )


def _login_and_get_token(client: TestClient, email: str, password: str) -> str:
    """Authenticate via POST /api/auth/login and return the issued JWT."""
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def _auth_headers(token: str) -> dict:
    """Return Bearer Authorization headers for a JWT token."""
    return {"Authorization": f"Bearer {token}"}


def _create_user_with_headers(
    client: TestClient,
    db_session,
    *,
    name: str = "History User",
    email: str = "history.user@example.com",
    role: UserRole = UserRole.USER,
) -> tuple[User, dict]:
    """Create a user, log in, and return both the DB user and Bearer headers."""
    password = "StrongPassword123"
    user = _create_db_user(
        db_session,
        name=name,
        email=email,
        password=password,
        role=role,
    )
    token = _login_and_get_token(client, email, password)
    return user, _auth_headers(token)


def _create_db_event(db_session, **overrides) -> Event:
    """Persist an Event directly in the test database."""
    data = {
        "event_code": "EVT-HIST-2099",
        "name": "Future Orchestra Gala",
        "venue": "Symphony Hall",
        "category": "Music",
        "event_date": datetime(2099, 12, 20, 19, 30, tzinfo=timezone.utc),
        "ticket_price": Decimal("60.00"),
        "total_seats": 100,
        "available_seats": 90,
    }
    data.update(overrides)
    event = Event(**data)
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)
    return event


def _create_db_booking(
    db_session,
    *,
    user: User,
    event: Event,
    tickets: int = 2,
    total_price: Decimal = Decimal("120.00"),
    status: BookingStatus = BookingStatus.CONFIRMED,
    booking_date: Optional[datetime] = None,
) -> Booking:
    """Persist a Booking directly in the test database."""
    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=tickets,
        total_price=total_price,
        status=status,
        booking_date=booking_date or datetime.now(timezone.utc),
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(booking)
    return booking


def _freeze_app_datetime(monkeypatch, frozen_now: datetime) -> None:
    """Freeze datetime.now() across loaded app route, service, and repository modules."""

    class _FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is None:
                return frozen_now.replace(tzinfo=None)
            return frozen_now.astimezone(tz)

    target_prefixes = ("app.routes.", "app.services.", "app.repositories.")
    for module_name, module in list(sys.modules.items()):
        if module is None or not module_name.startswith(target_prefixes):
            continue
        if getattr(module, "datetime", None) is datetime:
            monkeypatch.setattr(module, "datetime", _FrozenDateTime)


# ---------------------------------------------------------------------------
# A. Booking History – GET /api/bookings/me
# ---------------------------------------------------------------------------


def test_booking_history_requires_authentication(client):
    """Unauthenticated GET /api/bookings/me must return 401."""
    response = client.get(MY_BOOKINGS_URL)

    assert response.status_code == 401


@pytest.mark.parametrize("token_mode", ["invalid", "expired"])
def test_booking_history_rejects_invalid_or_expired_token(
    client, db_session, token_mode
):
    """GET /api/bookings/me must reject invalid or expired bearer tokens with 401."""
    user = _create_db_user(
        db_session, name="Token User", email="hist.token@example.com"
    )
    if token_mode == "invalid":
        token = "not.a.valid.jwt"
    else:
        token = create_access_token(
            data={"sub": user.email, "role": "User"},
            expires_delta=timedelta(seconds=-10),
        )

    response = client.get(MY_BOOKINGS_URL, headers=_auth_headers(token))

    assert response.status_code == 401


def test_booking_history_returns_empty_list_when_user_has_no_bookings(
    client, db_session
):
    """Authenticated user with no bookings must receive 200 and an empty list."""
    _, user_headers = _create_user_with_headers(
        client, db_session, name="Empty User", email="empty.user@example.com"
    )
    other_user = _create_db_user(
        db_session, name="Other Buyer", email="other.buyer@example.com"
    )
    event = _create_db_event(db_session)
    _create_db_booking(db_session, user=other_user, event=event, tickets=3)

    response = client.get(MY_BOOKINGS_URL, headers=user_headers)

    assert response.status_code == 200
    assert response.json() == []


def test_booking_history_returns_only_authenticated_users_bookings_with_details(
    client, db_session
):
    """GET /api/bookings/me returns all bookings of the caller and isolates others."""
    owner, owner_headers = _create_user_with_headers(
        client, db_session, name="Owner User", email="owner@example.com"
    )
    other_user = _create_db_user(
        db_session, name="Stranger User", email="stranger@example.com"
    )
    event_one = _create_db_event(
        db_session,
        event_code="EVT-ME-1",
        ticket_price=Decimal("45.00"),
    )
    event_two = _create_db_event(
        db_session,
        event_code="EVT-ME-2",
        ticket_price=Decimal("100.00"),
    )

    booking_one = _create_db_booking(
        db_session,
        user=owner,
        event=event_one,
        tickets=2,
        total_price=Decimal("90.00"),
        status=BookingStatus.CONFIRMED,
    )
    booking_two = _create_db_booking(
        db_session,
        user=owner,
        event=event_two,
        tickets=3,
        total_price=Decimal("300.00"),
        status=BookingStatus.CANCELLED,
    )
    foreign_booking = _create_db_booking(
        db_session,
        user=other_user,
        event=event_one,
        tickets=5,
        total_price=Decimal("225.00"),
        status=BookingStatus.CONFIRMED,
    )

    response = client.get(MY_BOOKINGS_URL, headers=owner_headers)

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 2

    returned_ids = {item["id"] for item in data}
    assert returned_ids == {booking_one.id, booking_two.id}
    assert foreign_booking.id not in returned_ids

    by_id = {item["id"]: item for item in data}
    first = by_id[booking_one.id]
    assert first["user_id"] == owner.id
    assert first["event_id"] == event_one.id
    assert first["tickets"] == 2
    assert Decimal(str(first["total_price"])) == Decimal("90.00")
    assert first["status"] == "Confirmed"
    assert isinstance(first.get("booking_date"), str)
    datetime.fromisoformat(first["booking_date"].replace("Z", "+00:00"))
    assert "password" not in first
    assert "hashed_password" not in first

    second = by_id[booking_two.id]
    assert second["user_id"] == owner.id
    assert second["event_id"] == event_two.id
    assert second["tickets"] == 3
    assert Decimal(str(second["total_price"])) == Decimal("300.00")
    assert second["status"] == "Cancelled"


def test_booking_history_accessible_to_user_and_admin_roles_isolated_per_account(
    client, db_session
):
    """Both User and Admin roles can view their own booking history without cross-leak."""
    regular_user, user_headers = _create_user_with_headers(
        client,
        db_session,
        name="Regular Viewer",
        email="reg.viewer@example.com",
        role=UserRole.USER,
    )
    admin_user, admin_headers = _create_user_with_headers(
        client,
        db_session,
        name="Admin Viewer",
        email="admin.viewer@example.com",
        role=UserRole.ADMIN,
    )
    event = _create_db_event(db_session, event_code="EVT-ROLE-HIST")
    user_booking = _create_db_booking(
        db_session, user=regular_user, event=event, tickets=1, total_price=Decimal("60.00")
    )
    admin_booking = _create_db_booking(
        db_session, user=admin_user, event=event, tickets=4, total_price=Decimal("240.00")
    )

    user_resp = client.get(MY_BOOKINGS_URL, headers=user_headers)
    admin_resp = client.get(MY_BOOKINGS_URL, headers=admin_headers)

    assert user_resp.status_code == 200
    assert [item["id"] for item in user_resp.json()] == [user_booking.id]

    assert admin_resp.status_code == 200
    assert [item["id"] for item in admin_resp.json()] == [admin_booking.id]


# ---------------------------------------------------------------------------
# B. Booking Cancellation – POST /api/bookings/{booking_id}/cancel
# ---------------------------------------------------------------------------


def test_cancel_booking_requires_authentication(client, db_session):
    """Unauthenticated POST /api/bookings/{booking_id}/cancel must return 401."""
    user = _create_db_user(db_session, name="Anon Target", email="anontarget@example.com")
    event = _create_db_event(db_session, total_seats=50, available_seats=40)
    booking = _create_db_booking(db_session, user=user, event=event, tickets=4)

    response = client.post(_cancel_url(booking.id))

    assert response.status_code == 401
    db_session.refresh(booking)
    db_session.refresh(event)
    assert booking.status == BookingStatus.CONFIRMED
    assert event.available_seats == 40


@pytest.mark.parametrize("token_mode", ["invalid", "expired"])
def test_cancel_booking_rejects_invalid_or_expired_token(
    client, db_session, token_mode
):
    """Cancellation must reject invalid or expired tokens with 401 and leave DB unchanged."""
    user = _create_db_user(
        db_session, name="Cancel Token User", email="cancel.token@example.com"
    )
    event = _create_db_event(db_session, total_seats=50, available_seats=45)
    booking = _create_db_booking(db_session, user=user, event=event, tickets=5)

    if token_mode == "invalid":
        token = "invalid.jwt.token"
    else:
        token = create_access_token(
            data={"sub": user.email, "role": "User"},
            expires_delta=timedelta(seconds=-10),
        )

    response = client.post(_cancel_url(booking.id), headers=_auth_headers(token))

    assert response.status_code == 401
    db_session.refresh(booking)
    db_session.refresh(event)
    assert booking.status == BookingStatus.CONFIRMED
    assert event.available_seats == 45


def test_owner_can_cancel_booking_and_restore_seats(client, db_session):
    """Booking owner cancelling before event start sets Cancelled and restores seats."""
    user, headers = _create_user_with_headers(
        client, db_session, name="Canceller", email="canceller@example.com"
    )
    event = _create_db_event(
        db_session,
        event_code="EVT-CANCEL-OK",
        ticket_price=Decimal("75.00"),
        total_seats=50,
        available_seats=42,
    )
    booking = _create_db_booking(
        db_session,
        user=user,
        event=event,
        tickets=8,
        total_price=Decimal("600.00"),
    )

    response = client.post(_cancel_url(booking.id), headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == booking.id
    assert data["user_id"] == user.id
    assert data["event_id"] == event.id
    assert data["tickets"] == 8
    assert Decimal(str(data["total_price"])) == Decimal("600.00")
    assert data["status"] == "Cancelled"

    db_session.refresh(booking)
    db_session.refresh(event)
    assert booking.status == BookingStatus.CANCELLED
    assert event.available_seats == 50


def test_admin_owner_can_cancel_own_booking(client, db_session):
    """An Admin user who owns a booking should be able to cancel it."""
    admin, admin_headers = _create_user_with_headers(
        client,
        db_session,
        name="Admin Canceller",
        email="admin.canceller@example.com",
        role=UserRole.ADMIN,
    )
    event = _create_db_event(db_session, total_seats=30, available_seats=27)
    booking = _create_db_booking(
        db_session, user=admin, event=event, tickets=3, total_price=Decimal("180.00")
    )

    response = client.post(_cancel_url(booking.id), headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["status"] == "Cancelled"
    db_session.refresh(booking)
    db_session.refresh(event)
    assert booking.status == BookingStatus.CANCELLED
    assert event.available_seats == 30


def test_non_owner_cannot_cancel_another_users_booking(client, db_session):
    """Another regular user or non-owner Admin must be rejected with 403."""
    owner = _create_db_user(
        db_session, name="Booking Owner", email="real.owner@example.com"
    )
    _, other_user_headers = _create_user_with_headers(
        client,
        db_session,
        name="Other User",
        email="other.user@example.com",
        role=UserRole.USER,
    )
    _, other_admin_headers = _create_user_with_headers(
        client,
        db_session,
        name="Other Admin",
        email="other.admin@example.com",
        role=UserRole.ADMIN,
    )
    event = _create_db_event(db_session, total_seats=40, available_seats=35)
    booking = _create_db_booking(
        db_session, user=owner, event=event, tickets=5, total_price=Decimal("300.00")
    )

    user_resp = client.post(_cancel_url(booking.id), headers=other_user_headers)
    assert user_resp.status_code == 403

    admin_resp = client.post(_cancel_url(booking.id), headers=other_admin_headers)
    assert admin_resp.status_code == 403

    db_session.refresh(booking)
    db_session.refresh(event)
    assert booking.status == BookingStatus.CONFIRMED
    assert event.available_seats == 35


def test_cancel_nonexistent_booking_returns_404(client, db_session):
    """Cancelling a nonexistent booking ID must return 404 with booking detail."""
    _, headers = _create_user_with_headers(client, db_session)

    response = client.post(_cancel_url(99999), headers=headers)

    assert response.status_code == 404
    detail = response.json().get("detail", "")
    assert "booking" in detail.lower()


@pytest.mark.parametrize(
    "past_offset",
    [timedelta(days=30), timedelta(minutes=5), timedelta(seconds=1)],
)
def test_cancel_booking_after_event_start_is_rejected(
    client, db_session, past_offset
):
    """Cancellation after the event has started must be rejected without modifying DB."""
    user, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(
        db_session,
        event_date=datetime.now(timezone.utc) - past_offset,
        total_seats=50,
        available_seats=46,
    )
    booking = _create_db_booking(db_session, user=user, event=event, tickets=4)

    response = client.post(_cancel_url(booking.id), headers=headers)

    assert response.status_code in (400, 409)
    db_session.refresh(booking)
    db_session.refresh(event)
    assert booking.status == BookingStatus.CONFIRMED
    assert event.available_seats == 46


def test_cancel_booking_at_exact_event_start_time_is_rejected(
    client, db_session, monkeypatch
):
    """Cancellation at the exact frozen event start timestamp must be rejected."""
    user, headers = _create_user_with_headers(client, db_session)
    frozen_now = datetime(2099, 6, 15, 12, 0, 0, tzinfo=timezone.utc)
    event = _create_db_event(
        db_session,
        event_date=frozen_now,
        total_seats=50,
        available_seats=45,
    )
    booking = _create_db_booking(db_session, user=user, event=event, tickets=5)

    _freeze_app_datetime(monkeypatch, frozen_now)

    response = client.post(_cancel_url(booking.id), headers=headers)

    assert response.status_code in (400, 409)
    db_session.refresh(booking)
    db_session.refresh(event)
    assert booking.status == BookingStatus.CONFIRMED
    assert event.available_seats == 45


def test_cancel_already_cancelled_booking_is_rejected(client, db_session):
    """Cancelling a booking whose status is already Cancelled must be rejected."""
    user, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=50, available_seats=47)
    booking = _create_db_booking(
        db_session,
        user=user,
        event=event,
        tickets=3,
        status=BookingStatus.CANCELLED,
    )

    response = client.post(_cancel_url(booking.id), headers=headers)

    assert response.status_code in (400, 409)
    db_session.refresh(booking)
    db_session.refresh(event)
    assert booking.status == BookingStatus.CANCELLED
    assert event.available_seats == 47


def test_repeated_cancellation_restores_seats_only_once(client, db_session):
    """Second cancellation attempt on the same booking must fail and not double-restore."""
    user, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=20, available_seats=0)
    booking = _create_db_booking(db_session, user=user, event=event, tickets=6)

    first_resp = client.post(_cancel_url(booking.id), headers=headers)
    assert first_resp.status_code == 200
    assert first_resp.json()["status"] == "Cancelled"
    db_session.refresh(event)
    assert event.available_seats == 6

    second_resp = client.post(_cancel_url(booking.id), headers=headers)
    assert second_resp.status_code in (400, 409)
    db_session.refresh(booking)
    db_session.refresh(event)
    assert booking.status == BookingStatus.CANCELLED
    assert event.available_seats == 6


def test_booking_history_reflects_cancelled_status_after_cancellation(
    client, db_session
):
    """Booking created via API and then cancelled must show Cancelled in /api/bookings/me."""
    user, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(
        db_session,
        event_code="EVT-E2E-CANCEL",
        ticket_price=Decimal("40.00"),
        total_seats=10,
        available_seats=10,
    )

    book_resp = client.post(_book_url(event.id), json={"tickets": 4}, headers=headers)
    assert book_resp.status_code == 201
    booking_id = book_resp.json()["id"]

    cancel_resp = client.post(_cancel_url(booking_id), headers=headers)
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "Cancelled"

    history_resp = client.get(MY_BOOKINGS_URL, headers=headers)
    assert history_resp.status_code == 200
    items = history_resp.json()
    assert len(items) == 1
    assert items[0]["id"] == booking_id
    assert items[0]["user_id"] == user.id
    assert items[0]["event_id"] == event.id
    assert items[0]["tickets"] == 4
    assert items[0]["status"] == "Cancelled"

    db_session.refresh(event)
    assert event.available_seats == 10


# ---------------------------------------------------------------------------
# C. Transaction Atomicity & Concurrent Cancellation Safety
# ---------------------------------------------------------------------------


def test_failed_seat_restoration_rolls_back_booking_status_change(
    test_engine, client, db_session
):
    """If restoring Event seats fails mid-cancellation, booking stays Confirmed."""
    user, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=30, available_seats=25)
    booking = _create_db_booking(db_session, user=user, event=event, tickets=5)
    TestingSessionLocal = create_session_factory(test_engine)

    with test_engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TRIGGER abort_seat_restore
                BEFORE UPDATE OF available_seats ON events
                BEGIN
                    SELECT RAISE(ABORT, 'Simulated seat restoration failure');
                END;
                """
            )
        )

    try:
        with TestClient(app, raise_server_exceptions=False) as non_raising_client:
            response = non_raising_client.post(
                _cancel_url(booking.id), headers=headers
            )
        assert response.status_code in (409, 500)
    finally:
        with test_engine.begin() as conn:
            conn.execute(text("DROP TRIGGER IF EXISTS abort_seat_restore;"))

    verify_session = TestingSessionLocal()
    try:
        persisted_booking = verify_session.get(Booking, booking.id)
        persisted_event = verify_session.get(Event, event.id)
        assert persisted_booking.status == BookingStatus.CONFIRMED
        assert persisted_event.available_seats == 25
    finally:
        verify_session.close()


def test_failed_booking_status_update_rolls_back_seat_restoration(
    test_engine, client, db_session
):
    """If updating Booking status fails mid-cancellation, seats are not restored."""
    user, headers = _create_user_with_headers(client, db_session)
    event = _create_db_event(db_session, total_seats=30, available_seats=25)
    booking = _create_db_booking(db_session, user=user, event=event, tickets=5)
    TestingSessionLocal = create_session_factory(test_engine)

    with test_engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TRIGGER abort_booking_status_update
                BEFORE UPDATE OF status ON bookings
                BEGIN
                    SELECT RAISE(ABORT, 'Simulated booking status update failure');
                END;
                """
            )
        )

    try:
        with TestClient(app, raise_server_exceptions=False) as non_raising_client:
            response = non_raising_client.post(
                _cancel_url(booking.id), headers=headers
            )
        assert response.status_code in (409, 500)
    finally:
        with test_engine.begin() as conn:
            conn.execute(text("DROP TRIGGER IF EXISTS abort_booking_status_update;"))

    verify_session = TestingSessionLocal()
    try:
        persisted_booking = verify_session.get(Booking, booking.id)
        persisted_event = verify_session.get(Event, event.id)
        assert persisted_booking.status == BookingStatus.CONFIRMED
        assert persisted_event.available_seats == 25
    finally:
        verify_session.close()


def test_concurrent_cancellation_attempts_restore_seats_only_once(
    test_engine, db_session
):
    """Concurrent cancellations on the same booking must restore seats exactly once."""
    TestingSessionLocal = create_session_factory(test_engine)

    def _thread_safe_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    event = _create_db_event(db_session, total_seats=20, available_seats=12)

    app.dependency_overrides[get_db] = _thread_safe_get_db
    try:
        with TestClient(app) as setup_client:
            user, headers = _create_user_with_headers(
                setup_client,
                db_session,
                name="Concurrent Canceller",
                email="concurrent.cancel@example.com",
            )
            booking = _create_db_booking(
                db_session, user=user, event=event, tickets=8
            )

        async def _dispatch_concurrent_cancels() -> list[int]:
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://testserver"
            ) as async_client:
                responses = await asyncio.gather(
                    *(
                        async_client.post(_cancel_url(booking.id), headers=headers)
                        for _ in range(4)
                    )
                )
            return [resp.status_code for resp in responses]

        statuses = asyncio.run(_dispatch_concurrent_cancels())
    finally:
        app.dependency_overrides.clear()

    assert all(code in (200, 400, 409) for code in statuses)
    assert statuses.count(200) == 1

    verify_session = TestingSessionLocal()
    try:
        persisted_booking = verify_session.get(Booking, booking.id)
        persisted_event = verify_session.get(Event, event.id)
        assert persisted_booking.status == BookingStatus.CANCELLED
        assert persisted_event.available_seats == 20
        assert persisted_event.available_seats <= persisted_event.total_seats
    finally:
        verify_session.close()
