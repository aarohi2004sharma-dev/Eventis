from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.core.security import create_access_token, hash_password
from app.models.booking import Booking, BookingStatus
from app.models.event import Event
from app.models.user import User, UserRole
from app.repositories import user_repository

EVENTS_URL = "/api/events"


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


def _login_and_get_token(client, email: str, password: str) -> str:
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


def _create_admin_headers(client, db_session, email: str = "admin@example.com") -> dict:
    """Create an Admin user, log in, and return Authorization headers."""
    password = "AdminPassword123"
    _create_db_user(
        db_session,
        name="Event Admin",
        email=email,
        password=password,
        role=UserRole.ADMIN,
    )
    token = _login_and_get_token(client, email, password)
    return _auth_headers(token)


def _create_user_headers(client, db_session, email: str = "user@example.com") -> dict:
    """Create a regular User, log in, and return Authorization headers."""
    password = "UserPassword123"
    _create_db_user(
        db_session,
        name="Regular User",
        email=email,
        password=password,
        role=UserRole.USER,
    )
    token = _login_and_get_token(client, email, password)
    return _auth_headers(token)


def _valid_event_payload(**overrides) -> dict:
    """Return a valid event creation payload with optional overrides."""
    payload = {
        "event_code": "EVT-2099-001",
        "name": "Tech Summit 2099",
        "venue": "Grand Convention Center",
        "category": "Technology",
        "event_date": "2099-12-20T18:00:00Z",
        "ticket_price": "99.50",
        "total_seats": 100,
        "available_seats": 100,
    }
    payload.update(overrides)
    return payload


def _create_db_event(db_session, **overrides) -> Event:
    """Persist an Event directly in the test database."""
    data = {
        "event_code": "EVT-2099-100",
        "name": "Seeded Concert",
        "venue": "City Arena",
        "category": "Music",
        "event_date": datetime(2099, 12, 25, 20, 0, tzinfo=timezone.utc),
        "ticket_price": Decimal("75.00"),
        "total_seats": 200,
        "available_seats": 150,
    }
    data.update(overrides)
    event = Event(**data)
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)
    return event


# ---------------------------------------------------------------------------
# A. Create Event – POST /api/events
# ---------------------------------------------------------------------------


def test_admin_can_create_event_success(client, db_session):
    """Admin should be able to create an event and receive 201 with event details."""
    headers = _create_admin_headers(client, db_session)
    payload = _valid_event_payload()

    response = client.post(EVENTS_URL, json=payload, headers=headers)

    assert response.status_code == 201
    data = response.json()
    assert isinstance(data.get("id"), int)
    assert data["event_code"] == "EVT-2099-001"
    assert data["name"] == "Tech Summit 2099"
    assert data["venue"] == "Grand Convention Center"
    assert data["category"] == "Technology"
    assert Decimal(str(data["ticket_price"])) == Decimal("99.50")
    assert data["total_seats"] == 100
    assert data["available_seats"] == 100
    assert "event_date" in data
    assert "created_at" in data


def test_create_event_is_saved_in_database(client, db_session):
    """Creating an event via POST /api/events should persist it in the database."""
    headers = _create_admin_headers(client, db_session)
    payload = _valid_event_payload(
        event_code="EVT-DB-001",
        name="Database Summit",
        venue="Hall A",
        category="Conference",
        ticket_price="149.99",
        total_seats=250,
        available_seats=200,
    )

    response = client.post(EVENTS_URL, json=payload, headers=headers)

    assert response.status_code == 201
    created_id = response.json()["id"]

    db_event = db_session.get(Event, created_id)
    assert db_event is not None
    assert db_event.event_code == "EVT-DB-001"
    assert db_event.name == "Database Summit"
    assert db_event.venue == "Hall A"
    assert db_event.category == "Conference"
    assert db_event.ticket_price == Decimal("149.99")
    assert db_event.total_seats == 250
    assert db_event.available_seats == 200
    assert db_event.created_at is not None


def test_normal_user_cannot_create_event(client, db_session):
    """Authenticated non-admin users must receive 403 when creating an event."""
    headers = _create_user_headers(client, db_session)

    response = client.post(EVENTS_URL, json=_valid_event_payload(), headers=headers)

    assert response.status_code == 403
    assert db_session.query(Event).count() == 0


def test_unauthenticated_user_cannot_create_event(client, db_session):
    """Unauthenticated requests to POST /api/events must receive 401."""
    response = client.post(EVENTS_URL, json=_valid_event_payload())

    assert response.status_code == 401
    assert db_session.query(Event).count() == 0


@pytest.mark.parametrize("token_mode", ["invalid", "expired"])
def test_create_event_rejects_invalid_or_expired_token(client, db_session, token_mode):
    """POST /api/events must reject invalid or expired bearer tokens with 401."""
    admin = _create_db_user(
        db_session,
        name="Admin User",
        email="admin@example.com",
        role=UserRole.ADMIN,
    )
    if token_mode == "invalid":
        token = "not.a.valid.jwt"
    else:
        token = create_access_token(
            data={"sub": admin.email, "role": "Admin"},
            expires_delta=timedelta(seconds=-10),
        )

    response = client.post(
        EVENTS_URL,
        json=_valid_event_payload(),
        headers=_auth_headers(token),
    )

    assert response.status_code == 401
    assert db_session.query(Event).count() == 0


def test_create_event_duplicate_event_code_is_rejected(client, db_session):
    """Creating an event with an existing event_code must fail with 409 Conflict."""
    headers = _create_admin_headers(client, db_session)
    first_payload = _valid_event_payload(event_code="EVT-DUP-001")
    duplicate_payload = _valid_event_payload(
        event_code="EVT-DUP-001",
        name="Duplicate Event Name",
    )

    first_response = client.post(EVENTS_URL, json=first_payload, headers=headers)
    assert first_response.status_code == 201

    duplicate_response = client.post(EVENTS_URL, json=duplicate_payload, headers=headers)
    assert duplicate_response.status_code == 409
    assert db_session.query(Event).count() == 1


@pytest.mark.parametrize(
    "missing_field",
    [
        "event_code",
        "name",
        "venue",
        "category",
        "event_date",
        "ticket_price",
        "total_seats",
        "available_seats",
    ],
)
def test_create_event_missing_required_fields_is_rejected(client, db_session, missing_field):
    """POST /api/events must reject payloads missing any required field with 422."""
    headers = _create_admin_headers(client, db_session)
    payload = _valid_event_payload()
    del payload[missing_field]

    response = client.post(EVENTS_URL, json=payload, headers=headers)

    assert response.status_code == 422
    assert db_session.query(Event).count() == 0


@pytest.mark.parametrize(
    "invalid_overrides",
    [
        {"ticket_price": "-1.00"},
        {"total_seats": -1, "available_seats": 0},
        {"available_seats": -1},
        {"total_seats": 50, "available_seats": 51},
        {"event_code": ""},
        {"name": ""},
        {"venue": ""},
        {"category": ""},
        {"event_date": "not-a-valid-datetime"},
    ],
)
def test_create_event_invalid_values_are_rejected(client, db_session, invalid_overrides):
    """POST /api/events must reject invalid field values with 422."""
    headers = _create_admin_headers(client, db_session)
    payload = _valid_event_payload(**invalid_overrides)

    response = client.post(EVENTS_URL, json=payload, headers=headers)

    assert response.status_code == 422
    assert db_session.query(Event).count() == 0


# ---------------------------------------------------------------------------
# B. List Events – GET /api/events
# ---------------------------------------------------------------------------


def test_list_events_public_returns_empty_list_when_no_events(client):
    """Unauthenticated GET /api/events should return 200 and an empty list."""
    response = client.get(EVENTS_URL)

    assert response.status_code == 200
    assert response.json() == []


def test_list_events_public_returns_all_seeded_events(client, db_session):
    """Unauthenticated GET /api/events should return all persisted events."""
    event_one = _create_db_event(
        db_session,
        event_code="EVT-LIST-001",
        name="Jazz Night",
        venue="Blue Note",
        category="Music",
        ticket_price=Decimal("45.00"),
        total_seats=120,
        available_seats=80,
    )
    event_two = _create_db_event(
        db_session,
        event_code="EVT-LIST-002",
        name="AI Expo",
        venue="Tech Park",
        category="Technology",
        ticket_price=Decimal("199.00"),
        total_seats=300,
        available_seats=300,
    )

    response = client.get(EVENTS_URL)

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 2

    by_code = {item["event_code"]: item for item in data}
    assert set(by_code.keys()) == {"EVT-LIST-001", "EVT-LIST-002"}

    first = by_code["EVT-LIST-001"]
    assert first["id"] == event_one.id
    assert first["name"] == "Jazz Night"
    assert first["venue"] == "Blue Note"
    assert first["category"] == "Music"
    assert Decimal(str(first["ticket_price"])) == Decimal("45.00")
    assert first["total_seats"] == 120
    assert first["available_seats"] == 80
    assert "event_date" in first
    assert "created_at" in first

    second = by_code["EVT-LIST-002"]
    assert second["id"] == event_two.id
    assert second["name"] == "AI Expo"


def test_list_events_accessible_to_authenticated_user_and_admin(client, db_session):
    """Both normal users and admins should be able to list events."""
    _create_db_event(db_session, event_code="EVT-AUTH-LIST")
    user_headers = _create_user_headers(client, db_session, email="viewer@example.com")
    admin_headers = _create_admin_headers(client, db_session, email="adminviewer@example.com")

    user_response = client.get(EVENTS_URL, headers=user_headers)
    admin_response = client.get(EVENTS_URL, headers=admin_headers)

    assert user_response.status_code == 200
    assert len(user_response.json()) == 1
    assert admin_response.status_code == 200
    assert len(admin_response.json()) == 1


def test_list_events_excludes_past_events(client, db_session):
    """GET /api/events must exclude events whose event_date is in the past."""
    _create_db_event(
        db_session,
        event_code="EVT-PAST-FAR",
        name="Past Gala",
        event_date=datetime(2020, 5, 1, 10, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-PAST-RECENT",
        name="Just Ended Workshop",
        event_date=datetime.now(timezone.utc) - timedelta(minutes=5),
    )
    _create_db_event(
        db_session,
        event_code="EVT-UPCOMING",
        name="Future Conference",
        event_date=datetime(2099, 1, 15, 18, 0, tzinfo=timezone.utc),
    )

    response = client.get(EVENTS_URL)

    assert response.status_code == 200
    data = response.json()
    assert [item["event_code"] for item in data] == ["EVT-UPCOMING"]


def test_list_events_returns_upcoming_events_in_chronological_order(client, db_session):
    """GET /api/events must return upcoming events sorted from earliest to latest."""
    _create_db_event(
        db_session,
        event_code="EVT-CHRON-3",
        name="Latest Event",
        event_date=datetime(2099, 6, 15, 18, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-CHRON-1",
        name="Earliest Event",
        event_date=datetime(2099, 1, 10, 9, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-CHRON-2",
        name="Middle Event",
        event_date=datetime(2099, 3, 20, 14, 30, tzinfo=timezone.utc),
    )

    response = client.get(EVENTS_URL)

    assert response.status_code == 200
    data = response.json()
    assert [item["event_code"] for item in data] == [
        "EVT-CHRON-1",
        "EVT-CHRON-2",
        "EVT-CHRON-3",
    ]


def test_list_events_excludes_event_occurring_at_current_time(client, db_session):
    """Events occurring at the current UTC time are no longer upcoming and are excluded."""
    current_utc_time = datetime.now(timezone.utc)
    _create_db_event(
        db_session,
        event_code="EVT-CURRENT",
        name="Happening Now",
        event_date=current_utc_time,
    )
    _create_db_event(
        db_session,
        event_code="EVT-FUTURE",
        name="Upcoming Later",
        event_date=datetime(2099, 1, 10, 9, 0, tzinfo=timezone.utc),
    )

    response = client.get(EVENTS_URL)

    assert response.status_code == 200
    data = response.json()
    assert [item["event_code"] for item in data] == ["EVT-FUTURE"]


# ---------------------------------------------------------------------------
# C. Update Event – PUT /api/events/{event_id}
# ---------------------------------------------------------------------------


def test_admin_can_partially_update_event(client, db_session):
    """Admin should be able to update selected fields of an existing event."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(
        db_session,
        event_code="EVT-UPD-001",
        name="Original Name",
        venue="Original Venue",
        category="Conference",
        ticket_price=Decimal("80.00"),
        total_seats=100,
        available_seats=90,
    )

    response = client.put(
        f"{EVENTS_URL}/{event.id}",
        json={
            "name": "Updated Name",
            "ticket_price": "110.50",
            "available_seats": 85,
        },
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == event.id
    assert data["event_code"] == "EVT-UPD-001"
    assert data["name"] == "Updated Name"
    assert data["venue"] == "Original Venue"
    assert data["category"] == "Conference"
    assert Decimal(str(data["ticket_price"])) == Decimal("110.50")
    assert data["total_seats"] == 100
    assert data["available_seats"] == 85

    db_session.refresh(event)
    assert event.name == "Updated Name"
    assert event.ticket_price == Decimal("110.50")
    assert event.available_seats == 85
    assert event.venue == "Original Venue"


def test_admin_can_update_all_event_fields(client, db_session):
    """Admin should be able to update every editable field on an event."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, event_code="EVT-FULL-OLD")
    new_payload = _valid_event_payload(
        event_code="EVT-FULL-NEW",
        name="Completely Updated Event",
        venue="New Arena",
        category="Sports",
        event_date="2027-01-15T19:30:00Z",
        ticket_price="250.00",
        total_seats=500,
        available_seats=450,
    )

    response = client.put(
        f"{EVENTS_URL}/{event.id}",
        json=new_payload,
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == event.id
    assert data["event_code"] == "EVT-FULL-NEW"
    assert data["name"] == "Completely Updated Event"
    assert data["venue"] == "New Arena"
    assert data["category"] == "Sports"
    assert Decimal(str(data["ticket_price"])) == Decimal("250.00")
    assert data["total_seats"] == 500
    assert data["available_seats"] == 450


def test_admin_updating_event_with_same_event_code_succeeds(client, db_session):
    """Updating an event while keeping its own event_code should succeed."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, event_code="EVT-SELF-001", name="Old Title")

    response = client.put(
        f"{EVENTS_URL}/{event.id}",
        json={"event_code": "EVT-SELF-001", "name": "New Title"},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["event_code"] == "EVT-SELF-001"
    assert response.json()["name"] == "New Title"


def test_normal_user_cannot_update_event(client, db_session):
    """Normal users must receive 403 when attempting to update an event."""
    headers = _create_user_headers(client, db_session)
    event = _create_db_event(db_session, event_code="EVT-LOCKED-1", name="Locked Name")

    response = client.put(
        f"{EVENTS_URL}/{event.id}",
        json={"name": "Hacked Name"},
        headers=headers,
    )

    assert response.status_code == 403
    db_session.refresh(event)
    assert event.name == "Locked Name"


def test_unauthenticated_user_cannot_update_event(client, db_session):
    """Unauthenticated PUT /api/events/{event_id} must return 401."""
    event = _create_db_event(db_session, event_code="EVT-LOCKED-2", name="Locked Name")

    response = client.put(f"{EVENTS_URL}/{event.id}", json={"name": "Hacked Name"})

    assert response.status_code == 401
    db_session.refresh(event)
    assert event.name == "Locked Name"


def test_update_nonexistent_event_returns_404(client, db_session):
    """Admin updating a non-existent event ID should receive 404 with event detail."""
    headers = _create_admin_headers(client, db_session)

    response = client.put(
        f"{EVENTS_URL}/99999",
        json={"name": "Does Not Exist"},
        headers=headers,
    )

    assert response.status_code == 404
    detail = response.json().get("detail", "")
    assert "event" in detail.lower()


def test_update_event_duplicate_event_code_is_rejected(client, db_session):
    """Updating an event_code to match another existing event must return 409."""
    headers = _create_admin_headers(client, db_session)
    _create_db_event(db_session, event_code="EVT-EXISTING-1")
    target_event = _create_db_event(db_session, event_code="EVT-EXISTING-2")

    response = client.put(
        f"{EVENTS_URL}/{target_event.id}",
        json={"event_code": "EVT-EXISTING-1"},
        headers=headers,
    )

    assert response.status_code == 409
    db_session.refresh(target_event)
    assert target_event.event_code == "EVT-EXISTING-2"


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"ticket_price": "-5.00"},
        {"total_seats": -1},
        {"available_seats": -1},
        {"total_seats": 10, "available_seats": 11},
        {"name": ""},
        {"venue": ""},
        {"category": ""},
        {"event_code": ""},
    ],
)
def test_update_event_invalid_values_are_rejected(client, db_session, invalid_payload):
    """PUT /api/events/{event_id} must reject invalid field values with 422."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, event_code="EVT-VAL-UPD")

    response = client.put(
        f"{EVENTS_URL}/{event.id}",
        json=invalid_payload,
        headers=headers,
    )

    assert response.status_code == 422


def test_update_event_available_seats_cannot_exceed_existing_total_seats(client, db_session):
    """Partially updating seats so available_seats > total_seats must be rejected."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(
        db_session,
        event_code="EVT-SEATS-UPD",
        total_seats=50,
        available_seats=50,
    )

    response = client.put(
        f"{EVENTS_URL}/{event.id}",
        json={"available_seats": 60},
        headers=headers,
    )

    assert response.status_code in (400, 422)
    db_session.refresh(event)
    assert event.available_seats == 50


def test_update_event_total_seats_cannot_be_reduced_below_available_seats(client, db_session):
    """Partially reducing total_seats below current available_seats must be rejected."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(
        db_session,
        event_code="EVT-TOTAL-UPD",
        total_seats=50,
        available_seats=50,
    )

    response = client.put(
        f"{EVENTS_URL}/{event.id}",
        json={"total_seats": 40},
        headers=headers,
    )

    assert response.status_code in (400, 422)
    db_session.refresh(event)
    assert event.total_seats == 50


def test_create_event_normalizes_non_utc_timezone_for_upcoming_comparison(client, db_session):
    """Non-UTC offset datetimes must be converted to UTC so past-time filtering stays accurate."""
    headers = _create_admin_headers(client, db_session)
    ist = timezone(timedelta(hours=5, minutes=30))
    # 10 minutes ago in UTC, expressed with a +05:30 offset (wall-clock ahead of UTC)
    past_in_utc_with_offset = (datetime.now(timezone.utc) - timedelta(minutes=10)).astimezone(ist)

    create_response = client.post(
        EVENTS_URL,
        json=_valid_event_payload(
            event_code="EVT-TZ-PAST",
            event_date=past_in_utc_with_offset.isoformat(),
        ),
        headers=headers,
    )
    assert create_response.status_code == 201

    list_response = client.get(EVENTS_URL)
    assert list_response.status_code == 200
    assert list_response.json() == []


# ---------------------------------------------------------------------------
# D. Delete Event – DELETE /api/events/{event_id}
# ---------------------------------------------------------------------------


def test_admin_can_delete_event(client, db_session):
    """Admin should be able to delete an existing event and remove it from DB."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, event_code="EVT-DEL-001")

    response = client.delete(f"{EVENTS_URL}/{event.id}", headers=headers)

    assert response.status_code == 204
    assert response.content == b""
    assert db_session.get(Event, event.id) is None

    list_response = client.get(EVENTS_URL)
    assert list_response.status_code == 200
    assert list_response.json() == []


def test_normal_user_cannot_delete_event(client, db_session):
    """Normal users must receive 403 when attempting to delete an event."""
    headers = _create_user_headers(client, db_session)
    event = _create_db_event(db_session, event_code="EVT-DEL-USER")

    response = client.delete(f"{EVENTS_URL}/{event.id}", headers=headers)

    assert response.status_code == 403
    assert db_session.get(Event, event.id) is not None


def test_unauthenticated_user_cannot_delete_event(client, db_session):
    """Unauthenticated DELETE /api/events/{event_id} must return 401."""
    event = _create_db_event(db_session, event_code="EVT-DEL-ANON")

    response = client.delete(f"{EVENTS_URL}/{event.id}")

    assert response.status_code == 401
    assert db_session.get(Event, event.id) is not None


def test_delete_nonexistent_event_returns_404(client, db_session):
    """Admin deleting a non-existent event ID should receive 404 with event detail."""
    headers = _create_admin_headers(client, db_session)

    response = client.delete(f"{EVENTS_URL}/99999", headers=headers)

    assert response.status_code == 404
    detail = response.json().get("detail", "")
    assert "event" in detail.lower()


def test_delete_event_twice_returns_404_on_second_attempt(client, db_session):
    """Deleting the same event a second time should return 404."""
    headers = _create_admin_headers(client, db_session)
    event = _create_db_event(db_session, event_code="EVT-DEL-TWICE")

    first_response = client.delete(f"{EVENTS_URL}/{event.id}", headers=headers)
    assert first_response.status_code == 204

    second_response = client.delete(f"{EVENTS_URL}/{event.id}", headers=headers)
    assert second_response.status_code == 404
    detail = second_response.json().get("detail", "")
    assert "event" in detail.lower()


def test_admin_cannot_delete_event_with_existing_bookings(client, db_session):
    """Events referenced by booking records must not be deleted (returns 409 Conflict)."""
    headers = _create_admin_headers(client, db_session)
    customer = _create_db_user(
        db_session,
        name="Booking Customer",
        email="customer@example.com",
        role=UserRole.USER,
    )
    event = _create_db_event(db_session, event_code="EVT-BOOKED-DEL")
    booking = Booking(
        user_id=customer.id,
        event_id=event.id,
        tickets=2,
        total_price=Decimal("150.00"),
        status=BookingStatus.CONFIRMED,
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(booking)

    response = client.delete(f"{EVENTS_URL}/{event.id}", headers=headers)

    assert response.status_code == 409
    assert db_session.get(Event, event.id) is not None
    assert db_session.get(Booking, booking.id) is not None
