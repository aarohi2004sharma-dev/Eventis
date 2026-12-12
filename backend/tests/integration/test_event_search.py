from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.core.security import hash_password
from app.models.event import Event
from app.models.user import User, UserRole
from app.repositories import user_repository

EVENTS_SEARCH_URL = "/api/events/search"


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


def _create_auth_headers(
    client,
    db_session,
    *,
    email: str,
    role: UserRole,
) -> dict:
    """Create a user with the requested role, log in, and return Bearer headers."""
    password = "TestPassword123"
    _create_db_user(
        db_session,
        name=f"{role.value} Tester",
        email=email,
        password=password,
        role=role,
    )
    token = _login_and_get_token(client, email, password)
    return {"Authorization": f"Bearer {token}"}


def _create_db_event(db_session, **overrides) -> Event:
    """Persist an Event directly in the test database."""
    data = {
        "event_code": "EVT-SEARCH-001",
        "name": "Seeded Tech Summit",
        "venue": "Grand Convention Center",
        "category": "Technology",
        "event_date": datetime(2099, 6, 15, 18, 0, tzinfo=timezone.utc),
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
# A. Public Access, Empty Results & No-Filter Behaviour
# ---------------------------------------------------------------------------


def test_search_events_public_no_filters_returns_all_upcoming_events(client, db_session):
    """Unauthenticated GET /api/events/search with no filters returns all upcoming events."""
    later = _create_db_event(
        db_session,
        event_code="EVT-SRCH-LATER",
        name="Autumn Jazz Festival",
        venue="Symphony Hall",
        category="Music",
        event_date=datetime(2099, 9, 20, 19, 30, tzinfo=timezone.utc),
        ticket_price=Decimal("120.00"),
    )
    earlier = _create_db_event(
        db_session,
        event_code="EVT-SRCH-EARLIER",
        name="Spring AI Expo",
        venue="Tech Arena",
        category="Technology",
        event_date=datetime(2099, 4, 10, 10, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("50.00"),
    )

    response = client.get(EVENTS_SEARCH_URL)

    assert response.status_code == 200
    data = response.json()
    assert [item["event_code"] for item in data] == [
        "EVT-SRCH-EARLIER",
        "EVT-SRCH-LATER",
    ]
    assert data[0]["id"] == earlier.id
    assert data[1]["id"] == later.id
    assert Decimal(str(data[0]["ticket_price"])) == Decimal("50.00")


def test_search_events_accessible_to_authenticated_user_and_admin(client, db_session):
    """Authenticated regular users and admins should also be able to search events."""
    _create_db_event(db_session, event_code="EVT-SRCH-AUTH", name="Cloud Summit")
    user_headers = _create_auth_headers(
        client, db_session, email="searcher@example.com", role=UserRole.USER
    )
    admin_headers = _create_auth_headers(
        client, db_session, email="adminsearcher@example.com", role=UserRole.ADMIN
    )

    user_response = client.get(
        EVENTS_SEARCH_URL, params={"name": "Cloud"}, headers=user_headers
    )
    admin_response = client.get(
        EVENTS_SEARCH_URL, params={"name": "Cloud"}, headers=admin_headers
    )

    assert user_response.status_code == 200
    assert [item["event_code"] for item in user_response.json()] == ["EVT-SRCH-AUTH"]
    assert admin_response.status_code == 200
    assert [item["event_code"] for item in admin_response.json()] == ["EVT-SRCH-AUTH"]


def test_search_events_returns_empty_list_when_database_has_no_events(client):
    """GET /api/events/search should return 200 and [] when no events exist."""
    response = client.get(EVENTS_SEARCH_URL)

    assert response.status_code == 200
    assert response.json() == []


def test_search_events_returns_empty_list_when_no_events_match(client, db_session):
    """GET /api/events/search should return 200 and [] when filters match nothing."""
    _create_db_event(
        db_session,
        event_code="EVT-NOMATCH-1",
        name="Classical Evening",
        venue="Opera House",
        category="Music",
        ticket_price=Decimal("90.00"),
    )

    response = client.get(
        EVENTS_SEARCH_URL,
        params={"name": "Robotics", "category": "Technology"},
    )

    assert response.status_code == 200
    assert response.json() == []


# ---------------------------------------------------------------------------
# B. Text Search & Filtering (Name, Venue, Category)
# ---------------------------------------------------------------------------


def test_search_events_by_name_exact_and_partial_match(client, db_session):
    """Name search should support both exact and partial substring matches."""
    _create_db_event(
        db_session,
        event_code="EVT-NAME-1",
        name="Python Summit",
        event_date=datetime(2099, 5, 1, 10, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-NAME-2",
        name="Global Cloud Summit 2099",
        event_date=datetime(2099, 5, 2, 10, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-NAME-3",
        name="Jazz Night",
        event_date=datetime(2099, 5, 3, 10, 0, tzinfo=timezone.utc),
    )

    exact_response = client.get(EVENTS_SEARCH_URL, params={"name": "Python Summit"})
    assert exact_response.status_code == 200
    assert [item["event_code"] for item in exact_response.json()] == ["EVT-NAME-1"]

    partial_response = client.get(EVENTS_SEARCH_URL, params={"name": "Summit"})
    assert partial_response.status_code == 200
    assert [item["event_code"] for item in partial_response.json()] == [
        "EVT-NAME-1",
        "EVT-NAME-2",
    ]


def test_search_events_by_name_is_case_insensitive(client, db_session):
    """Name search must be case-insensitive."""
    _create_db_event(
        db_session,
        event_code="EVT-CASE-1",
        name="Acoustic Jazz Night",
        event_date=datetime(2099, 5, 10, 20, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-CASE-2",
        name="JAZZ & Blues Gala",
        event_date=datetime(2099, 5, 11, 20, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-CASE-3",
        name="Rock Marathon",
        event_date=datetime(2099, 5, 12, 20, 0, tzinfo=timezone.utc),
    )

    response = client.get(EVENTS_SEARCH_URL, params={"name": "jAzZ"})

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "EVT-CASE-1",
        "EVT-CASE-2",
    ]


def test_search_events_by_venue_partial_and_case_insensitive(client, db_session):
    """Venue filter should match partial strings case-insensitively."""
    _create_db_event(
        db_session,
        event_code="EVT-VEN-1",
        venue="City Arena",
        event_date=datetime(2099, 5, 10, 18, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-VEN-2",
        venue="Metro Sports Arena North",
        event_date=datetime(2099, 5, 11, 18, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-VEN-3",
        venue="Grand Theater",
        event_date=datetime(2099, 5, 12, 18, 0, tzinfo=timezone.utc),
    )

    response = client.get(EVENTS_SEARCH_URL, params={"venue": "arena"})

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "EVT-VEN-1",
        "EVT-VEN-2",
    ]


def test_search_events_by_category_partial_and_case_insensitive(client, db_session):
    """Category filter should match partial strings case-insensitively."""
    _create_db_event(
        db_session,
        event_code="EVT-CAT-1",
        category="Music",
        event_date=datetime(2099, 5, 10, 18, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-CAT-2",
        category="Live Musicals",
        event_date=datetime(2099, 5, 11, 18, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-CAT-3",
        category="Technology",
        event_date=datetime(2099, 5, 12, 18, 0, tzinfo=timezone.utc),
    )

    response = client.get(EVENTS_SEARCH_URL, params={"category": "MUS"})

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "EVT-CAT-1",
        "EVT-CAT-2",
    ]


# ---------------------------------------------------------------------------
# C. Date Range Filtering & Boundary Conditions
# ---------------------------------------------------------------------------


def test_search_events_by_date_range_start_end_and_both(client, db_session):
    """start_date and end_date should filter events individually and together."""
    _create_db_event(
        db_session,
        event_code="EVT-DATE-1",
        event_date=datetime(2099, 3, 1, 12, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-DATE-2",
        event_date=datetime(2099, 6, 15, 12, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-DATE-3",
        event_date=datetime(2099, 10, 1, 12, 0, tzinfo=timezone.utc),
    )

    start_only = client.get(
        EVENTS_SEARCH_URL,
        params={"start_date": "2099-06-01T00:00:00Z"},
    )
    assert start_only.status_code == 200
    assert [item["event_code"] for item in start_only.json()] == [
        "EVT-DATE-2",
        "EVT-DATE-3",
    ]

    end_only = client.get(
        EVENTS_SEARCH_URL,
        params={"end_date": "2099-07-01T00:00:00Z"},
    )
    assert end_only.status_code == 200
    assert [item["event_code"] for item in end_only.json()] == [
        "EVT-DATE-1",
        "EVT-DATE-2",
    ]

    both_bounds = client.get(
        EVENTS_SEARCH_URL,
        params={
            "start_date": "2099-06-01T00:00:00Z",
            "end_date": "2099-07-01T00:00:00Z",
        },
    )
    assert both_bounds.status_code == 200
    assert [item["event_code"] for item in both_bounds.json()] == ["EVT-DATE-2"]


def test_search_events_date_range_boundaries_are_inclusive(client, db_session):
    """Events exactly on start_date or end_date must be included in results."""
    start_dt = datetime(2099, 6, 10, 15, 0, 0, tzinfo=timezone.utc)
    end_dt = datetime(2099, 6, 20, 18, 0, 0, tzinfo=timezone.utc)

    _create_db_event(
        db_session,
        event_code="EVT-BEFORE-START",
        event_date=start_dt - timedelta(seconds=1),
    )
    _create_db_event(
        db_session,
        event_code="EVT-ON-START",
        event_date=start_dt,
    )
    _create_db_event(
        db_session,
        event_code="EVT-ON-END",
        event_date=end_dt,
    )
    _create_db_event(
        db_session,
        event_code="EVT-AFTER-END",
        event_date=end_dt + timedelta(seconds=1),
    )

    response = client.get(
        EVENTS_SEARCH_URL,
        params={
            "start_date": "2099-06-10T15:00:00Z",
            "end_date": "2099-06-20T18:00:00Z",
        },
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "EVT-ON-START",
        "EVT-ON-END",
    ]


def test_search_events_date_range_normalizes_non_utc_timezone_offsets(client, db_session):
    """Non-UTC timezone offsets in date filters must be converted to UTC accurately."""
    # 2099-06-10T10:00:00+05:30 == 2099-06-10T04:30:00Z
    _create_db_event(
        db_session,
        event_code="EVT-TZ-OUT",
        event_date=datetime(2099, 6, 10, 4, 29, 59, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-TZ-IN",
        event_date=datetime(2099, 6, 10, 4, 30, 0, tzinfo=timezone.utc),
    )

    response = client.get(
        EVENTS_SEARCH_URL,
        params={"start_date": "2099-06-10T10:00:00+05:30"},
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == ["EVT-TZ-IN"]


def test_search_events_supports_date_only_query_boundaries(client, db_session):
    """Date-only YYYY-MM-DD filters should span start-of-day to end-of-day inclusively."""
    _create_db_event(
        db_session,
        event_code="EVT-DAY-BEFORE",
        event_date=datetime(2099, 6, 9, 23, 59, 59, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-DAY-START",
        event_date=datetime(2099, 6, 10, 0, 0, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-DAY-END",
        event_date=datetime(2099, 6, 12, 23, 59, 59, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-DAY-AFTER",
        event_date=datetime(2099, 6, 13, 0, 0, 0, tzinfo=timezone.utc),
    )

    response = client.get(
        EVENTS_SEARCH_URL,
        params={"start_date": "2099-06-10", "end_date": "2099-06-12"},
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "EVT-DAY-START",
        "EVT-DAY-END",
    ]


# ---------------------------------------------------------------------------
# D. Price Filtering & Boundary Conditions
# ---------------------------------------------------------------------------


def test_search_events_by_min_price_inclusive(client, db_session):
    """min_price filter should return events with ticket_price >= min_price."""
    _create_db_event(
        db_session,
        event_code="EVT-PRICE-LOW",
        ticket_price=Decimal("49.99"),
        event_date=datetime(2099, 5, 1, 10, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-PRICE-EXACT",
        ticket_price=Decimal("50.00"),
        event_date=datetime(2099, 5, 2, 10, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-PRICE-HIGH",
        ticket_price=Decimal("125.00"),
        event_date=datetime(2099, 5, 3, 10, 0, tzinfo=timezone.utc),
    )

    response = client.get(EVENTS_SEARCH_URL, params={"min_price": "50.00"})

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "EVT-PRICE-EXACT",
        "EVT-PRICE-HIGH",
    ]


def test_search_events_by_max_price_inclusive(client, db_session):
    """max_price filter should return events with ticket_price <= max_price."""
    _create_db_event(
        db_session,
        event_code="EVT-PRICE-FREE",
        ticket_price=Decimal("0.00"),
        event_date=datetime(2099, 5, 1, 10, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-PRICE-CAP",
        ticket_price=Decimal("100.00"),
        event_date=datetime(2099, 5, 2, 10, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-PRICE-OVER",
        ticket_price=Decimal("100.01"),
        event_date=datetime(2099, 5, 3, 10, 0, tzinfo=timezone.utc),
    )

    response = client.get(EVENTS_SEARCH_URL, params={"max_price": "100.00"})

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "EVT-PRICE-FREE",
        "EVT-PRICE-CAP",
    ]


def test_search_events_by_price_range_and_equal_bounds(client, db_session):
    """Combining min_price and max_price should filter inclusively, including equal bounds."""
    _create_db_event(
        db_session,
        event_code="EVT-P1",
        ticket_price=Decimal("25.00"),
        event_date=datetime(2099, 5, 1, 10, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-P2",
        ticket_price=Decimal("50.00"),
        event_date=datetime(2099, 5, 2, 10, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-P3",
        ticket_price=Decimal("75.00"),
        event_date=datetime(2099, 5, 3, 10, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-P4",
        ticket_price=Decimal("100.00"),
        event_date=datetime(2099, 5, 4, 10, 0, tzinfo=timezone.utc),
    )

    range_response = client.get(
        EVENTS_SEARCH_URL, params={"min_price": "50.00", "max_price": "75.00"}
    )
    assert range_response.status_code == 200
    assert [item["event_code"] for item in range_response.json()] == [
        "EVT-P2",
        "EVT-P3",
    ]

    exact_response = client.get(
        EVENTS_SEARCH_URL, params={"min_price": "50.00", "max_price": "50.00"}
    )
    assert exact_response.status_code == 200
    assert [item["event_code"] for item in exact_response.json()] == ["EVT-P2"]


# ---------------------------------------------------------------------------
# E. Combined Filters, Empty Filters, Ordering & Upcoming-Only Behaviour
# ---------------------------------------------------------------------------


def test_search_events_combined_filters_use_and_logic(client, db_session):
    """All supplied filters must be combined with AND logic."""
    _create_db_event(
        db_session,
        event_code="EVT-MATCH-ALL",
        name="Indie Rock Live",
        venue="Central Hall",
        category="Music",
        event_date=datetime(2099, 7, 15, 20, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("80.00"),
    )
    _create_db_event(
        db_session,
        event_code="EVT-MISS-NAME",
        name="Pop Extravaganza",
        venue="Central Hall",
        category="Music",
        event_date=datetime(2099, 7, 15, 20, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("80.00"),
    )
    _create_db_event(
        db_session,
        event_code="EVT-MISS-VENUE",
        name="Indie Rock Live",
        venue="Riverside Park",
        category="Music",
        event_date=datetime(2099, 7, 15, 20, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("80.00"),
    )
    _create_db_event(
        db_session,
        event_code="EVT-MISS-CATEGORY",
        name="Indie Rock Live",
        venue="Central Hall",
        category="Comedy",
        event_date=datetime(2099, 7, 15, 20, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("80.00"),
    )
    _create_db_event(
        db_session,
        event_code="EVT-MISS-DATE",
        name="Indie Rock Live",
        venue="Central Hall",
        category="Music",
        event_date=datetime(2099, 8, 1, 20, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("80.00"),
    )
    _create_db_event(
        db_session,
        event_code="EVT-MISS-PRICE",
        name="Indie Rock Live",
        venue="Central Hall",
        category="Music",
        event_date=datetime(2099, 7, 15, 20, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("150.00"),
    )

    response = client.get(
        EVENTS_SEARCH_URL,
        params={
            "name": "rock",
            "venue": "central",
            "category": "music",
            "start_date": "2099-07-01T00:00:00Z",
            "end_date": "2099-07-31T23:59:59Z",
            "min_price": "50.00",
            "max_price": "100.00",
        },
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == ["EVT-MATCH-ALL"]


def test_search_events_empty_and_whitespace_filters_do_not_restrict_results(
    client, db_session
):
    """Empty or whitespace-only query parameters must not restrict search results."""
    _create_db_event(
        db_session,
        event_code="EVT-EMPTY-1",
        name="Event One",
        event_date=datetime(2099, 5, 1, 10, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-EMPTY-2",
        name="Event Two",
        event_date=datetime(2099, 5, 2, 10, 0, tzinfo=timezone.utc),
    )

    empty_params_response = client.get(
        EVENTS_SEARCH_URL,
        params={
            "name": "",
            "venue": "",
            "category": "",
            "start_date": "",
            "end_date": "",
            "min_price": "",
            "max_price": "",
        },
    )
    assert empty_params_response.status_code == 200
    assert [item["event_code"] for item in empty_params_response.json()] == [
        "EVT-EMPTY-1",
        "EVT-EMPTY-2",
    ]

    whitespace_params_response = client.get(
        EVENTS_SEARCH_URL,
        params={"name": "   ", "venue": "  ", "category": "\t"},
    )
    assert whitespace_params_response.status_code == 200
    assert [item["event_code"] for item in whitespace_params_response.json()] == [
        "EVT-EMPTY-1",
        "EVT-EMPTY-2",
    ]


def test_search_events_excludes_past_and_current_events_even_when_matching(
    client, db_session
):
    """Past and current events must be excluded even if they match all search filters."""
    _create_db_event(
        db_session,
        event_code="EVT-PAST-MATCH",
        name="Annual Tech Conf",
        venue="Main Hall",
        category="Technology",
        event_date=datetime(2020, 1, 10, 10, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("50.00"),
    )
    _create_db_event(
        db_session,
        event_code="EVT-NOW-MATCH",
        name="Annual Tech Conf",
        venue="Main Hall",
        category="Technology",
        event_date=datetime.now(timezone.utc),
        ticket_price=Decimal("50.00"),
    )
    _create_db_event(
        db_session,
        event_code="EVT-FUTURE-MATCH",
        name="Annual Tech Conf",
        venue="Main Hall",
        category="Technology",
        event_date=datetime(2099, 11, 10, 10, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("50.00"),
    )

    response = client.get(
        EVENTS_SEARCH_URL,
        params={
            "name": "Annual Tech",
            "start_date": "2019-01-01T00:00:00Z",
        },
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == ["EVT-FUTURE-MATCH"]


def test_search_events_returns_results_in_chronological_order(client, db_session):
    """Search results must be sorted chronologically by event_date asc, then id asc."""
    _create_db_event(
        db_session,
        event_code="EVT-ORD-3",
        name="Festival Day 3",
        event_date=datetime(2099, 8, 3, 18, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-ORD-1A",
        name="Festival Day 1 Morning",
        event_date=datetime(2099, 8, 1, 9, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-ORD-1B",
        name="Festival Day 1 Morning Encore",
        event_date=datetime(2099, 8, 1, 9, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-ORD-2",
        name="Festival Day 2",
        event_date=datetime(2099, 8, 2, 14, 0, tzinfo=timezone.utc),
    )

    response = client.get(EVENTS_SEARCH_URL, params={"name": "Festival"})

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == [
        "EVT-ORD-1A",
        "EVT-ORD-1B",
        "EVT-ORD-2",
        "EVT-ORD-3",
    ]


# ---------------------------------------------------------------------------
# F. Validation Errors (Invalid Dates & Price Ranges)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "invalid_params",
    [
        {"start_date": "not-a-date"},
        {"end_date": "2099-13-45T00:00:00Z"},
        {"start_date": "2099/06/01"},
        {
            "start_date": "2099-07-10T00:00:00Z",
            "end_date": "2099-07-01T00:00:00Z",
        },
    ],
)
def test_search_events_rejects_invalid_date_inputs(client, invalid_params):
    """Malformed date values or start_date > end_date must return 422."""
    response = client.get(EVENTS_SEARCH_URL, params=invalid_params)

    assert response.status_code == 422


def test_search_events_rejects_min_price_greater_than_max_price(client):
    """min_price greater than max_price must return a 422 validation error."""
    response = client.get(
        EVENTS_SEARCH_URL,
        params={"min_price": "150.00", "max_price": "50.00"},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "invalid_params",
    [
        {"min_price": "-1.00"},
        {"max_price": "-0.01"},
        {"min_price": "not-a-price"},
        {"max_price": "free"},
    ],
)
def test_search_events_rejects_invalid_or_negative_price_inputs(client, invalid_params):
    """Negative or non-numeric price query parameters must return 422."""
    response = client.get(EVENTS_SEARCH_URL, params=invalid_params)

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# G. Wildcard Escaping & Special Characters
# ---------------------------------------------------------------------------


def test_search_events_treats_percent_as_literal_not_wildcard(client, db_session):
    """Literal '%' in search text must not match arbitrary characters as a SQL wildcard."""
    _create_db_event(
        db_session,
        event_code="EVT-PCT-LITERAL",
        name="100% Live Concert",
        event_date=datetime(2099, 6, 1, 18, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-PCT-OTHER",
        name="1000 Live Concert",
        event_date=datetime(2099, 6, 2, 18, 0, tzinfo=timezone.utc),
    )

    by_prefix = client.get(EVENTS_SEARCH_URL, params={"name": "100%"})
    assert by_prefix.status_code == 200
    assert [item["event_code"] for item in by_prefix.json()] == ["EVT-PCT-LITERAL"]

    by_char = client.get(EVENTS_SEARCH_URL, params={"name": "%"})
    assert by_char.status_code == 200
    assert [item["event_code"] for item in by_char.json()] == ["EVT-PCT-LITERAL"]


def test_search_events_treats_underscore_as_literal_not_wildcard(client, db_session):
    """Literal '_' in search text must not act as a single-character SQL wildcard."""
    _create_db_event(
        db_session,
        event_code="EVT-UND-LITERAL",
        name="Jazz_Night_2099",
        event_date=datetime(2099, 6, 1, 18, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-UND-SPACE",
        name="Jazz Night 2099",
        event_date=datetime(2099, 6, 2, 18, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-UND-CHAR",
        name="JazzXNightX2099",
        event_date=datetime(2099, 6, 3, 18, 0, tzinfo=timezone.utc),
    )

    response = client.get(EVENTS_SEARCH_URL, params={"name": "Jazz_Night"})

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == ["EVT-UND-LITERAL"]


def test_search_events_treats_backslash_as_literal_not_escape(client, db_session):
    """Literal backslashes in search text must match literally without breaking escaping."""
    _create_db_event(
        db_session,
        event_code="EVT-BS-LITERAL",
        name=r"Rock \ Roll Gala",
        event_date=datetime(2099, 6, 1, 18, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-BS-SPACE",
        name="Rock   Roll Gala",
        event_date=datetime(2099, 6, 2, 18, 0, tzinfo=timezone.utc),
    )
    _create_db_event(
        db_session,
        event_code="EVT-BS-PCT",
        name="Rock % Roll Gala",
        event_date=datetime(2099, 6, 3, 18, 0, tzinfo=timezone.utc),
    )

    response = client.get(EVENTS_SEARCH_URL, params={"name": r"Rock \ Roll"})

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == ["EVT-BS-LITERAL"]


def test_search_events_combined_filters_with_special_characters(client, db_session):
    """Combined AND filters must handle %, _, and backslash literally across text fields."""
    _create_db_event(
        db_session,
        event_code="EVT-SPEC-MATCH",
        name=r"50% Off_VIP\Pass",
        venue=r"Hall_A\Main",
        category="VIP_100%",
        event_date=datetime(2099, 7, 10, 18, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("45.00"),
    )
    _create_db_event(
        db_session,
        event_code="EVT-SPEC-WILDCARD-TRAP",
        name="500 OffXVIPXPass",
        venue="HallXAXMain",
        category="VIPX1000",
        event_date=datetime(2099, 7, 10, 18, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("45.00"),
    )
    _create_db_event(
        db_session,
        event_code="EVT-SPEC-PRICE-MISS",
        name=r"50% Off_VIP\Pass",
        venue=r"Hall_A\Main",
        category="VIP_100%",
        event_date=datetime(2099, 7, 10, 18, 0, tzinfo=timezone.utc),
        ticket_price=Decimal("90.00"),
    )

    response = client.get(
        EVENTS_SEARCH_URL,
        params={
            "name": r"50% off_vip\pass",
            "venue": r"hall_a\main",
            "category": "vip_100%",
            "start_date": "2099-07-01",
            "end_date": "2099-07-31",
            "min_price": "40.00",
            "max_price": "50.00",
        },
    )

    assert response.status_code == 200
    assert [item["event_code"] for item in response.json()] == ["EVT-SPEC-MATCH"]
