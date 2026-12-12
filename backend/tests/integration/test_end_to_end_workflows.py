from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

from app.core.security import hash_password
from app.database.session import create_session_factory
from app.models.booking import Booking, BookingStatus
from app.models.event import Event
from app.models.user import User, UserRole
from app.repositories import user_repository

REGISTER_URL = "/api/auth/register"
LOGIN_URL = "/api/auth/login"
EVENTS_URL = "/api/events"
EVENTS_SEARCH_URL = "/api/events/search"
MY_BOOKINGS_URL = "/api/bookings/me"


def _book_url(event_id: int) -> str:
    return f"/api/events/{event_id}/book"


def _cancel_url(booking_id: int) -> str:
    return f"/api/bookings/{booking_id}/cancel"


def _add_seats_url(event_id: int) -> str:
    return f"/api/events/{event_id}/add-seats"


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _register_and_login(
    client,
    *,
    name: str,
    email: str,
    password: str = "StrongPassword123",
    extra_register_fields: Optional[dict] = None,
) -> tuple[dict, dict]:
    """Register via API, log in via API, and return (user_json, auth_headers)."""
    payload = {"name": name, "email": email, "password": password}
    if extra_register_fields:
        payload.update(extra_register_fields)

    reg_resp = client.post(REGISTER_URL, json=payload)
    assert reg_resp.status_code == 201

    login_resp = client.post(
        LOGIN_URL,
        json={"email": email.strip(), "password": password},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    return reg_resp.json(), _auth_headers(token)


def _create_admin_and_login(
    client,
    db_session,
    *,
    name: str = "Site Admin",
    email: str = "admin@example.com",
    password: str = "AdminPassword123",
) -> tuple[User, dict]:
    """Seed an Admin account in DB and log in via POST /api/auth/login."""
    admin = user_repository.create_user(
        db_session,
        name=name,
        email=email,
        hashed_password=hash_password(password),
        role=UserRole.ADMIN,
    )
    login_resp = client.post(
        LOGIN_URL,
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 200
    return admin, _auth_headers(login_resp.json()["access_token"])


def _event_payload(**overrides) -> dict:
    """Build a valid future event payload for POST /api/events."""
    future_date = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    payload = {
        "event_code": "EVT-E2E-001",
        "name": "Global Tech Conference",
        "venue": "Metro Convention Hall",
        "category": "Technology",
        "event_date": future_date,
        "ticket_price": "75.00",
        "total_seats": 10,
        "available_seats": 10,
    }
    payload.update(overrides)
    return payload


# ---------------------------------------------------------------------------
# 1. Complete End-to-End Customer & Admin Workflow
# ---------------------------------------------------------------------------


def test_e2e_register_login_create_search_book_history_cancel_rebook(
    test_engine, client, db_session
):
    """Full lifecycle across auth, event creation, public search, booking, history, and cancel."""
    _, admin_headers = _create_admin_and_login(client, db_session)

    # Admin creates two upcoming events; only one matches search filters
    tech_resp = client.post(
        EVENTS_URL,
        json=_event_payload(
            event_code="EVT-FLOW-TECH",
            name="Python AI Summit",
            venue="Grand Tech Arena",
            category="Technology",
            event_date="2099-06-15T18:00:00Z",
            ticket_price="80.00",
            total_seats=5,
            available_seats=5,
        ),
        headers=admin_headers,
    )
    assert tech_resp.status_code == 201
    tech_event_id = tech_resp.json()["id"]

    music_resp = client.post(
        EVENTS_URL,
        json=_event_payload(
            event_code="EVT-FLOW-MUSIC",
            name="Midnight Jazz Gala",
            venue="Blue Note Hall",
            category="Music",
            event_date="2099-05-10T20:00:00Z",
            ticket_price="120.00",
            total_seats=20,
            available_seats=20,
        ),
        headers=admin_headers,
    )
    assert music_resp.status_code == 201

    # Public listing returns both events in chronological order
    public_list = client.get(EVENTS_URL)
    assert public_list.status_code == 200
    assert [e["event_code"] for e in public_list.json()] == [
        "EVT-FLOW-MUSIC",
        "EVT-FLOW-TECH",
    ]

    # Public search filters accurately to the target event
    public_search = client.get(
        EVENTS_SEARCH_URL,
        params={
            "name": "python",
            "venue": "arena",
            "category": "tech",
            "start_date": "2099-06-01",
            "end_date": "2099-06-30",
            "min_price": "50.00",
            "max_price": "100.00",
        },
    )
    assert public_search.status_code == 200
    assert len(public_search.json()) == 1
    assert public_search.json()[0]["id"] == tech_event_id
    assert public_search.json()[0]["available_seats"] == 5

    # Two users register via API (including mixed-case/whitespace email) and log in
    alice_user, alice_headers = _register_and_login(
        client, name="Alice Flow", email="  Alice.Flow@Example.COM  "
    )
    bob_user, bob_headers = _register_and_login(
        client, name="Bob Flow", email="bob.flow@example.com"
    )

    # Alice books 3 seats; Bob books remaining 2 seats -> event sells out
    alice_book = client.post(
        _book_url(tech_event_id), json={"tickets": 3}, headers=alice_headers
    )
    assert alice_book.status_code == 201
    alice_booking_id = alice_book.json()["id"]
    assert alice_book.json()["user_id"] == alice_user["id"]
    assert Decimal(str(alice_book.json()["total_price"])) == Decimal("240.00")

    bob_book = client.post(
        _book_url(tech_event_id), json={"tickets": 2}, headers=bob_headers
    )
    assert bob_book.status_code == 201
    bob_booking_id = bob_book.json()["id"]
    assert bob_book.json()["user_id"] == bob_user["id"]

    # Public listing and search reflect 0 available seats
    after_sellout_search = client.get(EVENTS_SEARCH_URL, params={"name": "Python"})
    assert after_sellout_search.status_code == 200
    assert after_sellout_search.json()[0]["available_seats"] == 0

    # Further booking while sold out fails cleanly
    soldout_attempt = client.post(
        _book_url(tech_event_id), json={"tickets": 1}, headers=alice_headers
    )
    assert soldout_attempt.status_code == 409

    # Alice cancels her booking -> seats are restored publicly and in DB
    cancel_resp = client.post(_cancel_url(alice_booking_id), headers=alice_headers)
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "Cancelled"

    after_cancel_list = client.get(EVENTS_URL)
    tech_listed = next(e for e in after_cancel_list.json() if e["id"] == tech_event_id)
    assert tech_listed["available_seats"] == 3

    # Bob can now book 2 of the newly freed seats; Alice's history shows Cancelled
    bob_rebook = client.post(
        _book_url(tech_event_id), json={"tickets": 2}, headers=bob_headers
    )
    assert bob_rebook.status_code == 201

    alice_history = client.get(MY_BOOKINGS_URL, headers=alice_headers)
    assert alice_history.status_code == 200
    assert len(alice_history.json()) == 1
    assert alice_history.json()[0]["id"] == alice_booking_id
    assert alice_history.json()[0]["status"] == "Cancelled"

    bob_history = client.get(MY_BOOKINGS_URL, headers=bob_headers)
    assert bob_history.status_code == 200
    assert {item["id"] for item in bob_history.json()} == {
        bob_booking_id,
        bob_rebook.json()["id"],
    }
    assert all(item["status"] == "Confirmed" for item in bob_history.json())

    # Verify fresh-session DB seat accounting invariant
    TestingSessionLocal = create_session_factory(test_engine)
    verify_session = TestingSessionLocal()
    try:
        db_event = verify_session.get(Event, tech_event_id)
        confirmed_tickets = sum(
            b.tickets
            for b in verify_session.query(Booking)
            .filter(
                Booking.event_id == tech_event_id,
                Booking.status == BookingStatus.CONFIRMED,
            )
            .all()
        )
        assert db_event.total_seats == 5
        assert db_event.available_seats == 1
        assert confirmed_tickets == 4
        assert db_event.available_seats + confirmed_tickets == db_event.total_seats
    finally:
        verify_session.close()


# ---------------------------------------------------------------------------
# 2. Admin Seat Addition Integrated with Booking, Search & Cancellation
# ---------------------------------------------------------------------------


def test_e2e_admin_seat_addition_enables_new_bookings_and_preserves_cancellation(
    client, db_session
):
    """Adding seats after sellout updates public search, allows booking, and keeps cancel consistent."""
    _, admin_headers = _create_admin_and_login(client, db_session)
    _, buyer1_headers = _register_and_login(
        client, name="Buyer One", email="buyer1@example.com"
    )
    _, buyer2_headers = _register_and_login(
        client, name="Buyer Two", email="buyer2@example.com"
    )

    create_resp = client.post(
        EVENTS_URL,
        json=_event_payload(
            event_code="EVT-SEAT-E2E",
            name="Capacity Expansion Concert",
            total_seats=4,
            available_seats=4,
            ticket_price="50.00",
        ),
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    event_id = create_resp.json()["id"]

    # Buyer 1 sells out the event
    b1_resp = client.post(
        _book_url(event_id), json={"tickets": 4}, headers=buyer1_headers
    )
    assert b1_resp.status_code == 201
    b1_id = b1_resp.json()["id"]

    # Buyer 2 is blocked due to 0 seats
    assert (
        client.post(
            _book_url(event_id), json={"tickets": 2}, headers=buyer2_headers
        ).status_code
        == 409
    )

    # Admin adds 6 seats -> total_seats=10, available_seats=6
    add_resp = client.post(
        _add_seats_url(event_id), json={"seats": 6}, headers=admin_headers
    )
    assert add_resp.status_code == 200
    assert add_resp.json()["total_seats"] == 10
    assert add_resp.json()["available_seats"] == 6

    # Public search reflects new capacity
    search_resp = client.get(
        EVENTS_SEARCH_URL, params={"name": "Capacity Expansion"}
    )
    assert search_resp.status_code == 200
    assert search_resp.json()[0]["total_seats"] == 10
    assert search_resp.json()[0]["available_seats"] == 6

    # Buyer 2 can now book 5 tickets; Buyer 1 cancels 4 -> available_seats=5
    b2_resp = client.post(
        _book_url(event_id), json={"tickets": 5}, headers=buyer2_headers
    )
    assert b2_resp.status_code == 201

    cancel_b1 = client.post(_cancel_url(b1_id), headers=buyer1_headers)
    assert cancel_b1.status_code == 200
    assert cancel_b1.json()["status"] == "Cancelled"

    db_session.expire_all()
    persisted_event = db_session.get(Event, event_id)
    assert persisted_event.total_seats == 10
    assert persisted_event.available_seats == 5


# ---------------------------------------------------------------------------
# 3. Event Update Interaction with Search, Price Snapshots & Seat Consistency
# ---------------------------------------------------------------------------


def test_e2e_event_update_reflected_in_search_and_preserves_booking_price_snapshots(
    client, db_session
):
    """Updating event metadata/price updates public search while keeping existing booking prices."""
    _, admin_headers = _create_admin_and_login(client, db_session)
    _, buyer1_headers = _register_and_login(
        client, name="Early Bird", email="early@example.com"
    )
    _, buyer2_headers = _register_and_login(
        client, name="Late Buyer", email="late@example.com"
    )

    create_resp = client.post(
        EVENTS_URL,
        json=_event_payload(
            event_code="EVT-UPD-E2E",
            name="Spring Indie Night",
            venue="Old Hall",
            category="Music",
            ticket_price="40.00",
            total_seats=10,
            available_seats=10,
        ),
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    event_id = create_resp.json()["id"]

    # Buyer 1 books 2 tickets at $40.00
    b1_resp = client.post(
        _book_url(event_id), json={"tickets": 2}, headers=buyer1_headers
    )
    assert b1_resp.status_code == 201
    assert Decimal(str(b1_resp.json()["total_price"])) == Decimal("80.00")

    # Admin updates name, venue, and ticket_price
    upd_resp = client.put(
        f"{EVENTS_URL}/{event_id}",
        json={
            "name": "Summer Rock Festival",
            "venue": "New Stadium",
            "ticket_price": "95.00",
        },
        headers=admin_headers,
    )
    assert upd_resp.status_code == 200

    # Old search term no longer matches; new search term and price range match
    assert (
        client.get(EVENTS_SEARCH_URL, params={"name": "Spring Indie"}).json() == []
    )
    new_search = client.get(
        EVENTS_SEARCH_URL,
        params={"name": "Summer Rock", "venue": "Stadium", "min_price": "90.00"},
    )
    assert new_search.status_code == 200
    assert len(new_search.json()) == 1
    assert new_search.json()[0]["available_seats"] == 8

    # Buyer 2 books 3 tickets at updated $95.00 price
    b2_resp = client.post(
        _book_url(event_id), json={"tickets": 3}, headers=buyer2_headers
    )
    assert b2_resp.status_code == 201
    assert Decimal(str(b2_resp.json()["total_price"])) == Decimal("285.00")

    # Booking histories preserve each user's price snapshot
    b1_hist = client.get(MY_BOOKINGS_URL, headers=buyer1_headers).json()
    b2_hist = client.get(MY_BOOKINGS_URL, headers=buyer2_headers).json()
    assert Decimal(str(b1_hist[0]["total_price"])) == Decimal("80.00")
    assert Decimal(str(b2_hist[0]["total_price"])) == Decimal("285.00")


def test_e2e_admin_cannot_reduce_total_seats_below_booked_plus_available_capacity(
    client, db_session
):
    """Reducing total_seats when confirmed bookings exist must not corrupt capacity or break cancel."""
    _, admin_headers = _create_admin_and_login(client, db_session)
    _, buyer_headers = _register_and_login(
        client, name="Booked Buyer", email="booked.buyer@example.com"
    )

    create_resp = client.post(
        EVENTS_URL,
        json=_event_payload(
            event_code="EVT-SEAT-INV-1",
            total_seats=10,
            available_seats=10,
        ),
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    event_id = create_resp.json()["id"]

    # Buyer books 6 tickets -> total_seats=10, available_seats=4, confirmed=6
    book_resp = client.post(
        _book_url(event_id), json={"tickets": 6}, headers=buyer_headers
    )
    assert book_resp.status_code == 201
    booking_id = book_resp.json()["id"]

    # Admin attempts to shrink total_seats to 8 (below available_seats + confirmed = 10)
    reduce_resp = client.put(
        f"{EVENTS_URL}/{event_id}",
        json={"total_seats": 8},
        headers=admin_headers,
    )
    assert reduce_resp.status_code in (400, 422)

    db_session.expire_all()
    persisted_event = db_session.get(Event, event_id)
    assert persisted_event.total_seats == 10
    assert persisted_event.available_seats == 4

    # User's subsequent cancellation must succeed cleanly and restore all 10 seats
    cancel_resp = client.post(_cancel_url(booking_id), headers=buyer_headers)
    assert cancel_resp.status_code == 200
    db_session.expire_all()
    persisted_event = db_session.get(Event, event_id)
    assert persisted_event.available_seats == 10


def test_e2e_admin_cannot_increase_available_seats_above_unbooked_capacity(
    client, db_session
):
    """Updating available_seats so available_seats + confirmed_tickets > total_seats must fail."""
    _, admin_headers = _create_admin_and_login(client, db_session)
    _, buyer_headers = _register_and_login(
        client, name="First Buyer", email="first.buyer@example.com"
    )
    _, second_buyer_headers = _register_and_login(
        client, name="Second Buyer", email="second.buyer@example.com"
    )

    create_resp = client.post(
        EVENTS_URL,
        json=_event_payload(
            event_code="EVT-SEAT-INV-2",
            total_seats=10,
            available_seats=10,
        ),
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    event_id = create_resp.json()["id"]

    # Buyer books 6 tickets -> only 4 unbooked seats remain out of 10
    book_resp = client.post(
        _book_url(event_id), json={"tickets": 6}, headers=buyer_headers
    )
    assert book_resp.status_code == 201

    # Admin attempts to set available_seats=8 while 6 seats are already confirmed
    inflate_resp = client.put(
        f"{EVENTS_URL}/{event_id}",
        json={"available_seats": 8},
        headers=admin_headers,
    )
    assert inflate_resp.status_code in (400, 422)

    db_session.expire_all()
    persisted_event = db_session.get(Event, event_id)
    assert persisted_event.total_seats == 10
    assert persisted_event.available_seats == 4

    # Second buyer cannot oversell past the true 4 remaining seats
    oversell_resp = client.post(
        _book_url(event_id), json={"tickets": 5}, headers=second_buyer_headers
    )
    assert oversell_resp.status_code == 409


# ---------------------------------------------------------------------------
# 4. Cross-Feature Authorization, Role Changes & Ownership Isolation
# ---------------------------------------------------------------------------


def test_e2e_cross_feature_authorization_role_transitions_and_ownership_isolation(
    client, db_session
):
    """Role enforcement and booking ownership hold across auth, events, seats, and bookings."""
    admin_user, admin_headers = _create_admin_and_login(
        client, db_session, email="chief.admin@example.com"
    )
    # Public registration with role='Admin' must still yield User role
    sneaky_user, sneaky_headers = _register_and_login(
        client,
        name="Sneaky User",
        email="sneaky.e2e@example.com",
        extra_register_fields={"role": "Admin"},
    )
    assert sneaky_user["role"] == "User"

    # Admin creates an event
    create_resp = client.post(
        EVENTS_URL,
        json=_event_payload(event_code="EVT-AUTH-E2E", total_seats=10, available_seats=10),
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    event_id = create_resp.json()["id"]

    # Regular user is forbidden from all admin event & seat mutations
    assert (
        client.post(
            EVENTS_URL,
            json=_event_payload(event_code="EVT-NOPE"),
            headers=sneaky_headers,
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"{EVENTS_URL}/{event_id}",
            json={"name": "Hijacked"},
            headers=sneaky_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            _add_seats_url(event_id),
            json={"seats": 5},
            headers=sneaky_headers,
        ).status_code
        == 403
    )
    assert (
        client.delete(f"{EVENTS_URL}/{event_id}", headers=sneaky_headers).status_code
        == 403
    )

    # Regular user can book tickets; neither another user nor an Admin can cancel them
    book_resp = client.post(
        _book_url(event_id), json={"tickets": 3}, headers=sneaky_headers
    )
    assert book_resp.status_code == 201
    booking_id = book_resp.json()["id"]

    _, bystander_headers = _register_and_login(
        client, name="Bystander", email="bystander@example.com"
    )
    assert (
        client.post(_cancel_url(booking_id), headers=bystander_headers).status_code
        == 403
    )
    assert (
        client.post(_cancel_url(booking_id), headers=admin_headers).status_code == 403
    )
    assert client.get(MY_BOOKINGS_URL, headers=admin_headers).json() == []
    assert client.get(MY_BOOKINGS_URL, headers=bystander_headers).json() == []

    # Demoting the Admin in DB immediately revokes admin access on real event/seat endpoints
    admin_user.role = UserRole.USER
    db_session.commit()

    assert (
        client.post(
            EVENTS_URL,
            json=_event_payload(event_code="EVT-DEMOTED"),
            headers=admin_headers,
        ).status_code
        == 403
    )
    assert (
        client.post(
            _add_seats_url(event_id),
            json={"seats": 2},
            headers=admin_headers,
        ).status_code
        == 403
    )
    # Demoted user can still book as a regular user
    demoted_book = client.post(
        _book_url(event_id), json={"tickets": 1}, headers=admin_headers
    )
    assert demoted_book.status_code == 201

    db_session.expire_all()
    persisted_event = db_session.get(Event, event_id)
    assert persisted_event.available_seats == 6


# ---------------------------------------------------------------------------
# 5. Event Deletion Integrity Across Booking History & Public Search
# ---------------------------------------------------------------------------


def test_e2e_event_deletion_blocked_with_cancelled_booking_and_allowed_when_unbooked(
    client, db_session
):
    """Events with cancelled bookings remain protected (409); unbooked events delete cleanly."""
    _, admin_headers = _create_admin_and_login(client, db_session)
    _, buyer_headers = _register_and_login(
        client, name="History Keeper", email="keeper@example.com"
    )

    booked_resp = client.post(
        EVENTS_URL,
        json=_event_payload(
            event_code="EVT-DEL-HIST",
            name="Protected Event",
            total_seats=10,
            available_seats=10,
        ),
        headers=admin_headers,
    )
    assert booked_resp.status_code == 201
    booked_event_id = booked_resp.json()["id"]

    unbooked_resp = client.post(
        EVENTS_URL,
        json=_event_payload(
            event_code="EVT-DEL-FREE",
            name="Disposable Event",
            total_seats=10,
            available_seats=10,
        ),
        headers=admin_headers,
    )
    assert unbooked_resp.status_code == 201
    unbooked_event_id = unbooked_resp.json()["id"]

    # Book and then cancel on the first event
    booking_resp = client.post(
        _book_url(booked_event_id), json={"tickets": 2}, headers=buyer_headers
    )
    assert booking_resp.status_code == 201
    booking_id = booking_resp.json()["id"]

    cancel_resp = client.post(_cancel_url(booking_id), headers=buyer_headers)
    assert cancel_resp.status_code == 200

    # Deleting event referenced by a cancelled booking must be blocked to preserve history
    delete_booked = client.delete(
        f"{EVENTS_URL}/{booked_event_id}", headers=admin_headers
    )
    assert delete_booked.status_code == 409

    # Deleting the unbooked event succeeds and removes it from public list and search
    delete_unbooked = client.delete(
        f"{EVENTS_URL}/{unbooked_event_id}", headers=admin_headers
    )
    assert delete_unbooked.status_code == 204

    public_events = client.get(EVENTS_URL).json()
    assert [e["id"] for e in public_events] == [booked_event_id]
    assert (
        client.get(EVENTS_SEARCH_URL, params={"name": "Disposable"}).json() == []
    )

    # Buyer's cancelled booking history remains intact
    history = client.get(MY_BOOKINGS_URL, headers=buyer_headers).json()
    assert len(history) == 1
    assert history[0]["id"] == booking_id
    assert history[0]["event_id"] == booked_event_id
    assert history[0]["status"] == "Cancelled"
