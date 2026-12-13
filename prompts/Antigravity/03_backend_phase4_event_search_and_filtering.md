# Eventis Backend Phase 4 (Event Search & Filtering)

- **Conversation ID:** `25598375-1654-466d-8bef-4ac7ec5048d2`
- **Workspace:** `file:///Users/aarohisharma/Eventis`
- **Start Time (UTC):** 2026-12-12T03:14:56Z
- **Last Recorded Time (UTC):** 2026-12-12T03:57:07Z
- **Total Transcript Steps:** 115 (5 user messages, 10 assistant responses)
- **Complete Raw JSONL Log:** [`raw_jsonl/03_backend_phase4_event_search_and_filtering.jsonl`](raw_jsonl/03_backend_phase4_event_search_and_filtering.jsonl)

> Verbatim export extracted directly from Antigravity's local `transcript_full.jsonl` log without summarizing or rewriting conversation turns.

---

## User (Step 0 — 2026-12-12T03:14:56Z)

We are starting **Eventis Backend Phase 4: Event Search & Filtering**.

Follow our established strict TDD workflow: RED → GREEN → REFACTOR.

**IMPORTANT RULES**
- Do not modify any production implementation code during the RED stage.
- Do not skip tests or weaken existing tests.
- Do not introduce unnecessary dependencies.
- Follow the existing layered architecture: Routes → Services → Repositories.
- Reuse existing models, schemas, database configuration, fixtures, and conventions wherever appropriate.
- Preserve all existing functionality from Phases 1–3.

### Assessment Requirements

Implement the endpoint:

`GET /api/events/search`

It must support:
1. Search by event name.
2. Filter by venue.
3. Filter by category.
4. Filter by date range.
5. Filter by minimum ticket price.
6. Filter by maximum ticket price.
7. Combining multiple filters in a single request.

Expected search behaviour:
- Text matching should be case-insensitive and support partial matches.
- Multiple supplied filters must work together using AND logic.
- Minimum and maximum price boundaries should be inclusive.
- Date range boundaries should be inclusive.
- Unspecified or empty filters should not restrict results.
- Search results should contain upcoming events only, consistent with the existing public event listing.
- Results should be ordered chronologically, consistently with GET `/api/events`.
- Invalid date values and invalid price ranges (minimum greater than maximum) should return appropriate validation errors.
- Existing GET `/api/events` behaviour must remain unchanged.

Use sensible, consistent query parameter names based on the existing project conventions, and document them.

### RED Stage Tasks

1. Inspect the existing Event model, schemas, repository, service, routes, and integration tests.
2. Understand how upcoming events, UTC datetimes, and prices are currently handled.
3. Create comprehensive integration tests in a separate file:
   `backend/tests/integration/test_event_search.py`
4. Cover:
   - No filters.
   - Event name exact and partial matching.
   - Case-insensitive name matching.
   - Venue filtering.
   - Category filtering.
   - Date range filtering.
   - Minimum price filtering.
   - Maximum price filtering.
   - Combined filters.
   - Inclusive date and price boundaries.
   - Empty filters.
   - Invalid date inputs.
   - Minimum price greater than maximum price.
   - Past events excluded.
   - Correct chronological ordering.
   - No matching results.
   - Public access without authentication.
5. Use the existing test fixtures and isolated test database.
6. Run the new tests and the complete existing test suite.

### RED Stage Restrictions

- Do not create or modify production routes, services, repositories, models, or schemas.
- Do not implement the endpoint yet.
- Do not modify existing tests unless absolutely necessary; explain any unavoidable change first.
- Do not make tests pass by weakening assertions or changing expected behaviour.

### Final RED Report

Provide:
1. Files inspected.
2. New tests created and what they cover.
3. Test execution results.
4. Number of new tests.
5. Number of expected failures.
6. Number of existing tests that still pass.
7. Confirmation that no production implementation files were modified.
8. Any requirement ambiguities or design decisions that need attention.

Stop after completing RED. Wait for my review and approval before proceeding to GREEN.

---

## Assistant (Step 35 — 2026-12-12T03:16:44Z | `gemini-4-hydrogen-high`)

Running the complete backend test suite (`pytest -v`) to verify the RED baseline alongside the 28 new event search tests. Will report full results as soon as it finishes.

---

## Assistant (Step 37 — 2026-12-12T03:16:55Z | `gemini-4-hydrogen-high`)

### Phase 4 RED Stage Report — Event Search & Filtering

#### 1. Files Inspected
- [event.py](file:///Users/aarohisharma/Eventis/backend/app/models/event.py) — `Event` SQLAlchemy model (`name`, `venue`, `category`, timezone-aware UTC `event_date`, `Numeric(10, 2)` `ticket_price` with `>= 0` check constraint)
- [event.py](file:///Users/aarohisharma/Eventis/backend/app/schemas/event.py) — `EventBase`, `EventCreate`, `EventUpdate`, `EventResponse` (`Decimal` ticket prices `>= 0`, `datetime` `event_date`)
- [event_repository.py](file:///Users/aarohisharma/Eventis/backend/app/repositories/event_repository.py) — `list_upcoming_events` filtering `Event.event_date > current_time` ordered by `(Event.event_date.asc(), Event.id.asc())`
- [event_service.py](file:///Users/aarohisharma/Eventis/backend/app/services/event_service.py) — `_normalize_utc_datetime` and `datetime.now(timezone.utc)` cutoff handling
- [events.py](file:///Users/aarohisharma/Eventis/backend/app/routes/events.py) — `/api/events` router (`POST ""`, `GET ""`, `PUT "/{event_id}"`, `DELETE "/{event_id}"`)
- [auth.py](file:///Users/aarohisharma/Eventis/backend/app/routes/auth.py) and [main.py](file:///Users/aarohisharma/Eventis/backend/app/main.py)
- [connection.py](file:///Users/aarohisharma/Eventis/backend/app/database/connection.py) and [requirements.txt](file:///Users/aarohisharma/Eventis/backend/requirements.txt)
- [conftest.py](file:///Users/aarohisharma/Eventis/backend/tests/conftest.py) — isolated per-test SQLite `db_session` and FastAPI `client` fixtures
- [test_events.py](file:///Users/aarohisharma/Eventis/backend/tests/integration/test_events.py), [test_authorization.py](file:///Users/aarohisharma/Eventis/backend/tests/integration/test_authorization.py), [test_schemas.py](file:///Users/aarohisharma/Eventis/backend/tests/unit/test_schemas.py), and [test_event_model.py](file:///Users/aarohisharma/Eventis/backend/tests/unit/test_event_model.py)

---

#### 2. New Tests Created
Created [test_event_search.py](file:///Users/aarohisharma/Eventis/backend/tests/integration/test_event_search.py) targeting `GET /api/events/search` using the existing `client` and `db_session` fixtures:

- **Public access, empty results & no-filter behaviour**
  - `test_search_events_public_no_filters_returns_all_upcoming_events`: unauthenticated access with no filters returns all upcoming events sorted chronologically.
  - `test_search_events_accessible_to_authenticated_user_and_admin`: authenticated `User` and `Admin` tokens can query the endpoint.
  - `test_search_events_returns_empty_list_when_database_has_no_events`: returns `200` and `[]` on an empty DB.
  - `test_search_events_returns_empty_list_when_no_events_match`: returns `200` and `[]` when no events match.
- **Text search & filtering (`name`, `venue`, `category`)**
  - `test_search_events_by_name_exact_and_partial_match`: exact and partial substring matching on `name`.
  - `test_search_events_by_name_is_case_insensitive`: case-insensitive `name` matching.
  - `test_search_events_by_venue_partial_and_case_insensitive`: partial, case-insensitive `venue` filtering.
  - `test_search_events_by_category_partial_and_case_insensitive`: partial, case-insensitive `category` filtering.
- **Date range filtering (`start_date`, `end_date`)**
  - `test_search_events_by_date_range_start_end_and_both`: `start_date` alone, `end_date` alone, and both combined.
  - `test_search_events_date_range_boundaries_are_inclusive`: events matching exact `start_date` and `end_date` timestamps are included; 1 second outside is excluded.
  - `test_search_events_date_range_normalizes_non_utc_timezone_offsets`: non-UTC offsets (e.g., `+05:30`) are normalized to UTC for comparison.
  - `test_search_events_supports_date_only_query_boundaries`: `YYYY-MM-DD` date-only bounds span start-of-day (`00:00:00Z`) to end-of-day (`23:59:59Z`) inclusively.
- **Price filtering (`min_price`, `max_price`)**
  - `test_search_events_by_min_price_inclusive`: `ticket_price >= min_price`.
  - `test_search_events_by_max_price_inclusive`: `ticket_price <= max_price`.
  - `test_search_events_by_price_range_and_equal_bounds`: combined range and `min_price == max_price`.
- **Combined filters, empty filters, ordering & upcoming-only enforcement**
  - `test_search_events_combined_filters_use_and_logic`: combines all 7 filters (`name`, `venue`, `category`, `start_date`, `end_date`, `min_price`, `max_price`) and ensures AND semantics.
  - `test_search_events_empty_and_whitespace_filters_do_not_restrict_results`: empty strings (`""`) and whitespace-only values across all parameters do not restrict results.
  - `test_search_events_excludes_past_and_current_events_even_when_matching`: past events and events occurring at current UTC time are excluded even when matching `name` and a past `start_date`.
  - `test_search_events_returns_results_in_chronological_order`: verifies `(event_date ASC, id ASC)` ordering consistent with `GET /api/events`.
- **Validation errors**
  - `test_search_events_rejects_invalid_date_inputs` (4 parametrized cases): malformed date strings and `start_date > end_date` return `422`.
  - `test_search_events_rejects_min_price_greater_than_max_price`: `min_price > max_price` returns `422`.
  - `test_search_events_rejects_invalid_or_negative_price_inputs` (4 parametrized cases): negative or non-numeric `min_price`/`max_price` values return `422`.

---

#### 3. Test Execution Results
- `./venv/bin/pytest tests/integration/test_event_search.py -v` (run in `backend/`):
  - **28 failed** in `0.90s` (all failed with `405 Method Not Allowed`, since `/api/events/{event_id}` exists for `PUT`/`DELETE` while `GET /api/events/search` is not implemented yet).
- `./venv/bin/pytest -v` (run in `backend/`):
  - **259 collected**: **28 failed**, **231 passed** in `20.03s`.

#### 4–7. Summary Counts & Integrity Check
- **Number of new tests:** 28 (22 test functions including parametrized cases)
- **Number of expected failures:** 28
- **Number of existing tests that still pass:** 231
- **No production implementation files modified:** Confirmed via `git status --short` — only the new untracked file `backend/tests/integration/test_event_search.py` exists; no existing production or test files were modified.

---

#### 8. Requirement Ambiguities & Design Decisions for Review
Please confirm whether you agree with the following conventions before proceeding to **GREEN**:

1. **Query Parameter Names:**
   - `name`, `venue`, `category` (aligned directly with `Event` model/schema fields)
   - `start_date`, `end_date` (for inclusive date range filtering on `event_date`)
   - `min_price`, `max_price` (for inclusive price range filtering on `ticket_price`)
2. **Date Input Formats & Timezone Handling:**
   - Proposed supporting both full ISO-8601 datetimes (e.g., `2099-06-10T15:00:00Z` or `+05:30`, normalized to UTC like `event_service._normalize_utc_datetime`) **and** date-only `YYYY-MM-DD` strings (`start_date` expanded to `00:00:00Z` and `end_date` expanded to `23:59:59.999999Z`).
   - Also validating `start_date > end_date` as a `422` validation error alongside invalid date strings.
3. **Price Validation:**
   - Rejecting negative `min_price` / `max_price` (`< 0`, consistent with `EventBase.ticket_price >= 0`), non-numeric price strings, and `min_price > max_price` with `422`.
4. **Empty Query Parameter Values:**
   - Treating empty strings (`?name=&min_price=&start_date=`) and whitespace-only strings (`?name=   `) as unspecified (`None`) rather than letting FastAPI fail parsing empty strings into `datetime`/`Decimal` with `422`.
5. **Response Format & Pagination:**
   - Returning `List[EventResponse]` directly without pagination, consistent with `GET /api/events`.
6. **Text Matching Behaviour:**
   - Case-insensitive partial substring matching (`ILIKE` / `lower()`) for `name`, `venue`, and `category` (escaping `%` and `_` in user input during GREEN so literal characters don't act as SQL wildcards).

Waiting for your review and approval before moving to the **GREEN** stage.

---

## User (Step 38 — 2026-12-12T03:17:55Z)

Phase 4 RED stage has been reviewed and APPROVED.

Proceed to the **GREEN stage: Implement Event Search & Filtering**.

Follow the approved conventions from the RED report exactly.

### Implementation requirements

Implement `GET /api/events/search` using the existing layered architecture:

Routes → Services → Repositories.

1. Add the search endpoint to the existing events router.
2. Implement repository-level filtering using SQLAlchemy.
3. Implement service-level validation and date normalization.
4. Reuse existing Event models, EventResponse schema, database session, and project conventions.
5. Keep route handlers thin.
6. Support all seven query parameters:
   - `name`
   - `venue`
   - `category`
   - `start_date`
   - `end_date`
   - `min_price`
   - `max_price`
7. Use case-insensitive partial matching for text fields.
8. Escape `%` and `_` so they are treated as literal characters.
9. Apply all supplied filters together using AND logic.
10. Use inclusive date and price boundaries.
11. Support ISO-8601 datetimes with timezone offsets and date-only inputs.
12. Normalize date comparisons consistently to UTC.
13. Treat empty and whitespace-only query values as unspecified.
14. Reject invalid dates, negative prices, non-numeric prices, start dates after end dates, and minimum prices greater than maximum prices with HTTP 422.
15. Return upcoming events only, ordered by event date and ID.
16. Return `List[EventResponse]` directly, without pagination.
17. Keep the endpoint publicly accessible.
18. Do not modify the existing GET `/api/events` behaviour.

### GREEN testing

- Run all 28 new search tests.
- Run the complete existing test suite.
- Fix implementation problems rather than weakening or deleting tests.
- Do not modify the RED tests unless a genuine test defect is identified and explained first.
- Check that no unrelated production behaviour has changed.

### Final GREEN report

Provide:
- Files created or modified.
- Implementation details by architectural layer.
- Test results for the 28 search tests.
- Full test-suite results.
- Any remaining concerns.

Stop after GREEN. Do not begin REFACTOR or commit anything yet. Wait for my review.

---

## Assistant (Step 48 — 2026-12-12T03:18:37Z | `gemini-4-hydrogen-high`)

All 28 event search tests passed (`0.78s`). Waiting for the complete backend test suite (`pytest -v`) to finish so I can provide the full GREEN report.

---

## Assistant (Step 52 — 2026-12-12T03:18:51Z | `gemini-4-hydrogen-high`)

### Phase 4 GREEN Stage Report — Event Search & Filtering

#### 1. Files Created or Modified
- Modified:
  - [event_repository.py](file:///Users/aarohisharma/Eventis/backend/app/repositories/event_repository.py)
  - [event_service.py](file:///Users/aarohisharma/Eventis/backend/app/services/event_service.py)
  - [events.py](file:///Users/aarohisharma/Eventis/backend/app/routes/events.py)
- Unchanged since RED:
  - [test_event_search.py](file:///Users/aarohisharma/Eventis/backend/tests/integration/test_event_search.py) (all 28 RED tests kept intact)

---

#### 2. Implementation Details by Architectural Layer

1. **Repository Layer ([event_repository.py](file:///Users/aarohisharma/Eventis/backend/app/repositories/event_repository.py))**
   - Left `list_upcoming_events` unchanged so `GET /api/events` retains its exact Phase 2/3 behaviour.
   - Added `_escape_like_pattern` to escape `\`, `%`, and `_` in user text inputs before constructing `%...%` `ILIKE` patterns with `escape="\\"`.
   - Added `search_upcoming_events` starting from `Event.event_date > current_time` and conditionally composing SQLAlchemy `AND` filters for `name`, `venue`, `category` (case-insensitive `ilike`), inclusive `start_date`/`end_date` (`>=` / `<=`), and inclusive `min_price`/`max_price` (`>=` / `<=`), ordered by `(Event.event_date.asc(), Event.id.asc())`.

2. **Service Layer ([event_service.py](file:///Users/aarohisharma/Eventis/backend/app/services/event_service.py))**
   - Added `InvalidEventSearchError` for validation failures.
   - Added `_normalize_optional_text` to trim whitespace and treat empty/whitespace-only query inputs as `None`.
   - Added `_parse_search_datetime` supporting both `YYYY-MM-DD` date-only inputs (`00:00:00 UTC` for `start_date`, `23:59:59.999999 UTC` for `end_date`) and ISO-8601 datetimes (including `Z`/`z` and numeric timezone offsets, normalized to UTC via `_normalize_utc_datetime`).
   - Added `_parse_search_price` using `Decimal` with finite and non-negative (`>= 0`) validation.
   - Added `search_upcoming_events` to validate `start_date <= end_date` and `min_price <= max_price`, capture `datetime.now(timezone.utc)`, and delegate to `event_repository.search_upcoming_events`.

3. **Route Layer ([events.py](file:///Users/aarohisharma/Eventis/backend/app/routes/events.py))**
   - Registered `GET /api/events/search` (`search_events`) ahead of `/{event_id}` routes with `response_model=List[EventResponse]`, status `200`, and no authentication dependency (public access).
   - Declared and documented all 7 optional `Query` parameters (`name`, `venue`, `category`, `start_date`, `end_date`, `min_price`, `max_price`).
   - Kept the handler thin: delegates to `event_service.search_upcoming_events`, maps `InvalidEventSearchError` to HTTP `422` (`status.HTTP_422_UNPROCESSABLE_CONTENT`), and serializes results via `EventResponse.model_validate`.

---

#### 3. Test Results for the 28 Search Tests
- Command: `cd backend && ./venv/bin/pytest tests/integration/test_event_search.py -v`
- Result: **28 passed in 0.78s** (0 failed, 0 skipped).

#### 4. Full Test-Suite Results
- Command: `cd backend && ./venv/bin/pytest -v`
- Result: **259 passed in 20.06s** (28 new search tests + 231 existing tests, 0 failed, 0 skipped).
- Confirmed via `git status --short` that no unrelated files were modified.

---

#### 5. Remaining Concerns / Notes for Review
- No failing tests or regressions remain.
- During the **REFACTOR** stage (once approved), we can consider adding dedicated tests explicitly verifying `%` and `_` literal wildcard escaping (e.g., an event named `"100% Live_Show"`) and double-checking `event_service.py` / `events.py` helper structure and OpenAPI parameter metadata.

Stopping after **GREEN** for your review before starting **REFACTOR**.

---

## User (Step 53 — 2026-12-12T03:20:09Z)

Phase 4 GREEN stage has been reviewed and APPROVED.

Proceed to **Phase 4 REFACTOR**.

The current implementation passes all 259 tests. Preserve all existing behaviour and do not weaken or delete any tests.

### 1. Add Edge-Case Tests

In `backend/tests/integration/test_event_search.py`, add focused tests for:

- Literal `%` character matching in event names.
- Literal `_` character matching in event names.
- Literal backslash (`\`) matching in event names.
- Ensure these characters do not behave as SQL wildcards.
- Verify that combining filters still works correctly with special characters.

Do not duplicate existing tests unnecessarily.

### 2. Review the Implementation

Inspect:
- `event_repository.py`
- `event_service.py`
- `events.py`

Check for:
- Correct separation of responsibilities.
- Unnecessary duplicated code.
- Clear and maintainable helper functions.
- Correct SQLAlchemy filtering and wildcard escaping.
- Safe Decimal comparisons.
- Correct UTC and date-only boundary handling.
- Correct handling of empty inputs and invalid values.
- Proper HTTP 422 error responses.
- Correct public endpoint registration and route ordering.
- Accurate OpenAPI parameter descriptions and types.

### 3. Refactor Carefully

- Improve code only where there is a genuine benefit.
- Preserve existing endpoint behaviour.
- Do not introduce unnecessary dependencies.
- Do not modify unrelated files.
- Do not change existing tests just to make them pass.
- Keep the repository → service → route architecture.

### 4. Final Verification

Run:

`./venv/bin/pytest tests/integration/test_event_search.py -v`

Then:

`./venv/bin/pytest -v`

Also run:

`git diff --check`

### 5. Final REFACTOR Report

Provide:
1. New edge-case tests added.
2. Files modified.
3. Refactoring improvements.
4. New search test count.
5. Complete backend test count and results.
6. Git status and diff-check results.
7. Any remaining concerns.

**STOP after REFACTOR. Do not stage, commit, or push anything. Wait for my review and approval.**

---

## Assistant (Step 74 — 2026-12-12T03:20:59Z | `gemini-4-hydrogen-high`)

All 32 event search tests passed (`0.82s`) and `git diff --check` is clean. Waiting for the complete backend test suite (`pytest -v`) to finish before delivering the Final REFACTOR Report.

---

## Assistant (Step 76 — 2026-12-12T03:21:09Z | `gemini-4-hydrogen-high`)

### Phase 4 REFACTOR Stage Report — Event Search & Filtering

#### 1. New Edge-Case Tests Added
Added 4 focused integration tests to [test_event_search.py](file:///Users/aarohisharma/Eventis/backend/tests/integration/test_event_search.py) under Section G (*Wildcard Escaping & Special Characters*):
- `test_search_events_treats_percent_as_literal_not_wildcard`: verifies literal `%` in `name` (both `"100%"` and `"%"`) matches `"100% Live Concert"` and does not match `"1000 Live Concert"`.
- `test_search_events_treats_underscore_as_literal_not_wildcard`: verifies literal `_` in `name` (`"Jazz_Night"`) matches `"Jazz_Night_2099"` and does not match `"Jazz Night 2099"` or `"JazzXNightX2099"`.
- `test_search_events_treats_backslash_as_literal_not_escape`: verifies literal `\` in `name` (`r"Rock \ Roll"`) matches `r"Rock \ Roll Gala"` without breaking SQL `ESCAPE` handling.
- `test_search_events_combined_filters_with_special_characters`: verifies combining `name`, `venue`, `category`, `start_date`, `end_date`, `min_price`, and `max_price` with `%`, `_`, and `\` across text fields matches only the exact target event while rejecting wildcard-trap and price-mismatch events.

#### 2. Files Modified
- [event_repository.py](file:///Users/aarohisharma/Eventis/backend/app/repositories/event_repository.py)
- [event_service.py](file:///Users/aarohisharma/Eventis/backend/app/services/event_service.py)
- [events.py](file:///Users/aarohisharma/Eventis/backend/app/routes/events.py)
- [test_event_search.py](file:///Users/aarohisharma/Eventis/backend/tests/integration/test_event_search.py)

#### 3. Refactoring Improvements
- **[event_repository.py](file:///Users/aarohisharma/Eventis/backend/app/repositories/event_repository.py)**: Simplified `list_upcoming_events` to delegate directly to `search_upcoming_events(db, current_time=current_time)`, unifying the upcoming-only cutoff (`Event.event_date > current_time`) and chronological ordering `(Event.event_date.asc(), Event.id.asc())` without changing `GET /api/events` behaviour.
- **[event_service.py](file:///Users/aarohisharma/Eventis/backend/app/services/event_service.py)**: Replaced the duplicated multi-line `datetime(...)` constructors in `_parse_search_datetime` with `datetime.combine(parsed_date, time.max if is_end_bound else time.min, tzinfo=timezone.utc)`.
- **[events.py](file:///Users/aarohisharma/Eventis/backend/app/routes/events.py)**: Expanded OpenAPI `Query` parameter descriptions on `start_date`, `end_date`, `min_price`, and `max_price` with concrete format examples (`2099-06-01`, `2099-06-01T00:00:00Z`, `25.00`).

#### 4. New Search Test Count
- **32** tests in [test_event_search.py](file:///Users/aarohisharma/Eventis/backend/tests/integration/test_event_search.py) (28 from RED + 4 new edge-case tests): **32 passed in 0.82s**.

#### 5. Complete Backend Test Count & Results
- Command: `cd backend && ./venv/bin/pytest -v`
- Result: **263 passed in 19.98s** (32 search tests + 231 existing tests; 0 failed, 0 skipped).

#### 6. Git Status & Diff-Check Results
- `git diff --check`: exited with code `0` (no formatting/whitespace issues).
- `git status --short`:
  - `M backend/app/repositories/event_repository.py`
  - `M backend/app/routes/events.py`
  - `M backend/app/services/event_service.py`
  - `?? backend/tests/integration/test_event_search.py`
  Nothing has been staged, committed, or pushed.

#### 7. Remaining Concerns
- None. All search requirements, edge cases, and Phase 1–3 tests pass cleanly.

Waiting for your review and approval.

---

## User (Step 77 — 2026-12-12T03:23:40Z)

Phase 4 REFACTOR report reviewed. All 263 tests passing.

Before committing, perform a final code review only.

1. Show the complete `git diff` for all four modified files:
   - backend/app/repositories/event_repository.py
   - backend/app/services/event_service.py
   - backend/app/routes/events.py
   - backend/tests/integration/test_event_search.py

2. Specifically verify that changing `list_upcoming_events` to delegate to `search_upcoming_events` preserves the exact existing GET `/api/events` behaviour.

3. Check for unintended changes, duplicated logic, hidden regressions, and consistency with existing project conventions.

4. Confirm the final test count remains 263 passed.

5. Do not modify files, stage, commit, or push anything.

Present the findings and complete diff for review.

---

## Assistant (Step 89 — 2026-12-12T03:24:03Z | `gemini-4-hydrogen-high`)

Collecting complete diff and waiting for `pytest -q` (`task-82`) to finish so I can confirm the final 263-test count in the code review report.

---

## Assistant (Step 91 — 2026-12-12T03:24:07Z | `gemini-4-hydrogen-high`)

### Final Code Review — Phase 4: Event Search & Filtering

#### 1. Verification Summary

- **`list_upcoming_events` → `search_upcoming_events` Equivalence (`GET /api/events`)**
  - Calling `list_upcoming_events(db, current_time)` invokes `search_upcoming_events(db, current_time=current_time)` with all 7 optional filter arguments (`name`, `venue`, `category`, `start_date`, `end_date`, `min_price`, `max_price`) defaulting to `None`.
  - Inside `search_upcoming_events`, `query = db.query(Event).filter(Event.event_date > current_time)`, every `if ... is not None` filter branch is skipped, and `query.order_by(Event.event_date.asc(), Event.id.asc()).all()` executes the exact same SQL query (`WHERE events.event_date > ? ORDER BY events.event_date ASC, events.id ASC`) as the prior implementation.
  - `event_service.list_upcoming_events` and `list_events` in [events.py](file:///Users/aarohisharma/Eventis/backend/app/routes/events.py) are unchanged, and all existing `GET /api/events` tests pass.

- **Unintended Changes, Duplication, Regressions & Conventions**
  - **No unintended changes**: `git status --short` shows only `M backend/app/repositories/event_repository.py`, `M backend/app/routes/events.py`, `M backend/app/services/event_service.py`, and untracked `?? backend/tests/integration/test_event_search.py`. No unrelated files, models, schemas, dependencies, or existing tests were touched, and nothing was staged, committed, or pushed.
  - **No duplicated logic**: Text filters share a single loop with `_escape_like_pattern`; `_normalize_optional_text` is shared across text, datetime, and price inputs; `_normalize_utc_datetime` is reused for UTC normalization; `list_upcoming_events` delegates to `search_upcoming_events`.
  - **Conventions & edge cases**:
    - Layered separation (`Routes → Services → Repositories`) and HTTP `422` (`status.HTTP_422_UNPROCESSABLE_CONTENT`) match `update_event` in [events.py](file:///Users/aarohisharma/Eventis/backend/app/routes/events.py).
    - `@router.get("/search", ...)` is registered before `/{event_id}` routes and has no auth dependency (public access).
    - Minor note (no defect): in SQLite, `ILIKE` case-insensitivity applies to ASCII characters (SQLite limitation; PostgreSQL handles full Unicode `ILIKE`).

- **Final Test Count Confirmation**
  - Executed `cd backend && ./venv/bin/pytest -q`: **263 passed in 19.97s** (0 failed, 0 skipped).

---

#### 2. Complete `git diff` for All Four Files

##### A. Tracked Modified Files (`git diff`)

```diff
diff --git a/backend/app/repositories/event_repository.py b/backend/app/repositories/event_repository.py
index 0e0d366..06c5b0c 100644
--- a/backend/app/repositories/event_repository.py
+++ b/backend/app/repositories/event_repository.py
@@ -21,12 +21,48 @@ def get_event_by_code(db: Session, event_code: str) -> Optional[Event]:
 
 def list_upcoming_events(db: Session, current_time: datetime) -> List[Event]:
     """Return upcoming events strictly after current_time in chronological order."""
-    return (
-        db.query(Event)
-        .filter(Event.event_date > current_time)
-        .order_by(Event.event_date.asc(), Event.id.asc())
-        .all()
-    )
+    return search_upcoming_events(db, current_time=current_time)
+
+
+def _escape_like_pattern(value: str) -> str:
+    """Escape SQL LIKE wildcard characters so user input matches literally."""
+    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
+
+
+def search_upcoming_events(
+    db: Session,
+    *,
+    current_time: datetime,
+    name: Optional[str] = None,
+    venue: Optional[str] = None,
+    category: Optional[str] = None,
+    start_date: Optional[datetime] = None,
+    end_date: Optional[datetime] = None,
+    min_price: Optional[Decimal] = None,
+    max_price: Optional[Decimal] = None,
+) -> List[Event]:
+    """Return upcoming events matching all supplied filters in chronological order."""
+    query = db.query(Event).filter(Event.event_date > current_time)
+
+    for column, text_filter in (
+        (Event.name, name),
+        (Event.venue, venue),
+        (Event.category, category),
+    ):
+        if text_filter is not None:
+            pattern = f"%{_escape_like_pattern(text_filter)}%"
+            query = query.filter(column.ilike(pattern, escape="\\"))
+
+    if start_date is not None:
+        query = query.filter(Event.event_date >= start_date)
+    if end_date is not None:
+        query = query.filter(Event.event_date <= end_date)
+    if min_price is not None:
+        query = query.filter(Event.ticket_price >= min_price)
+    if max_price is not None:
+        query = query.filter(Event.ticket_price <= max_price)
+
+    return query.order_by(Event.event_date.asc(), Event.id.asc()).all()
 
 
 def has_bookings(db: Session, event_id: int) -> bool:
diff --git a/backend/app/routes/events.py b/backend/app/routes/events.py
index 153979a..11b8d8e 100644
--- a/backend/app/routes/events.py
+++ b/backend/app/routes/events.py
@@ -1,6 +1,6 @@
-from typing import List
+from typing import List, Optional
 
-from fastapi import APIRouter, Depends, HTTPException, Response, status
+from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
 from sqlalchemy.orm import Session
 
 from app.core.dependencies import require_admin
@@ -12,6 +12,7 @@ from app.services.event_service import (
     DuplicateEventCodeError,
     EventDeletionConflictError,
     EventNotFoundError,
+    InvalidEventSearchError,
     InvalidEventUpdateError,
 )
 
@@ -43,6 +44,69 @@ def list_events(db: Session = Depends(get_db)) -> List[EventResponse]:
     return [EventResponse.model_validate(event) for event in events]
 
 
+@router.get(
+    "/search",
+    response_model=List[EventResponse],
+    status_code=status.HTTP_200_OK,
+)
+def search_events(
+    name: Optional[str] = Query(
+        default=None,
+        description="Case-insensitive partial match on event name.",
+    ),
+    venue: Optional[str] = Query(
+        default=None,
+        description="Case-insensitive partial match on event venue.",
+    ),
+    category: Optional[str] = Query(
+        default=None,
+        description="Case-insensitive partial match on event category.",
+    ),
+    start_date: Optional[str] = Query(
+        default=None,
+        description=(
+            "Inclusive start date or datetime in ISO-8601 format "
+            "(e.g. 2099-06-01 or 2099-06-01T00:00:00Z)."
+        ),
+    ),
+    end_date: Optional[str] = Query(
+        default=None,
+        description=(
+            "Inclusive end date or datetime in ISO-8601 format "
+            "(e.g. 2099-06-30 or 2099-06-30T23:59:59Z)."
+        ),
+    ),
+    min_price: Optional[str] = Query(
+        default=None,
+        description="Inclusive minimum ticket price (>= 0, e.g. 25.00).",
+    ),
+    max_price: Optional[str] = Query(
+        default=None,
+        description="Inclusive maximum ticket price (>= 0, e.g. 150.00).",
+    ),
+    db: Session = Depends(get_db),
+) -> List[EventResponse]:
+    """Search and filter upcoming events in ascending chronological order (Public)."""
+    try:
+        events = event_service.search_upcoming_events(
+            db,
+            name=name,
+            venue=venue,
+            category=category,
+            start_date=start_date,
+            end_date=end_date,
+            min_price=min_price,
+            max_price=max_price,
+        )
+    except InvalidEventSearchError as exc:
+        raise HTTPException(
+            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
+            detail=str(exc),
+        ) from exc
+
+    return [EventResponse.model_validate(event) for event in events]
+
+
 @router.put("/{event_id}", response_model=EventResponse, status_code=status.HTTP_200_OK)
 def update_event(
     event_id: int,
diff --git a/backend/app/services/event_service.py b/backend/app/services/event_service.py
index 8084a55..6cc28b6 100644
--- a/backend/app/services/event_service.py
+++ b/backend/app/services/event_service.py
@@ -1,4 +1,6 @@
-from datetime import datetime, timezone
+from datetime import date, datetime, time, timezone
+from decimal import Decimal, InvalidOperation
+import re
 from typing import List, Optional
 
 from sqlalchemy.exc import IntegrityError
@@ -41,6 +43,13 @@ class EventDeletionConflictError(Exception):
         super().__init__(message)
 
 
+class InvalidEventSearchError(Exception):
+    """Raised when event search query parameters fail validation."""
+
+    def __init__(self, message: str = "Invalid event search parameters") -> None:
+        super().__init__(message)
+
+
 def _normalize_utc_datetime(value: datetime) -> datetime:
     """Normalize a datetime to timezone-aware UTC for consistent storage/queries."""
     if value.tzinfo is None:
@@ -92,6 +101,107 @@ def list_upcoming_events(db: Session) -> List[Event]:
     return event_repository.list_upcoming_events(db, current_utc_time)
 
 
+def _normalize_optional_text(value: Optional[str]) -> Optional[str]:
+    """Trim whitespace and convert empty strings to None."""
+    if value is None:
+        return None
+    stripped = value.strip()
+    return stripped or None
+
+
+def _parse_search_datetime(
+    raw_value: Optional[str], *, field_name: str, is_end_bound: bool
+) -> Optional[datetime]:
+    """Parse an ISO-8601 datetime or YYYY-MM-DD date string into UTC datetime."""
+    cleaned = _normalize_optional_text(raw_value)
+    if cleaned is None:
+        return None
+
+    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", cleaned):
+        try:
+            parsed_date = date.fromisoformat(cleaned)
+        except ValueError as exc:
+            raise InvalidEventSearchError(
+                f"Invalid {field_name}: '{cleaned}'"
+            ) from exc
+
+        bound_time = time.max if is_end_bound else time.min
+        return datetime.combine(parsed_date, bound_time, tzinfo=timezone.utc)
+
+    iso_candidate = f"{cleaned[:-1]}+00:00" if cleaned.endswith(("Z", "z")) else cleaned
+    try:
+        parsed_dt = datetime.fromisoformat(iso_candidate)
+    except ValueError as exc:
+        raise InvalidEventSearchError(f"Invalid {field_name}: '{cleaned}'") from exc
+
+    return _normalize_utc_datetime(parsed_dt)
+
+
+def _parse_search_price(
+    raw_value: Optional[str], *, field_name: str
+) -> Optional[Decimal]:
+    """Parse and validate a non-negative Decimal price filter."""
+    cleaned = _normalize_optional_text(raw_value)
+    if cleaned is None:
+        return None
+
+    try:
+        parsed_price = Decimal(cleaned)
+    except InvalidOperation as exc:
+        raise InvalidEventSearchError(f"Invalid {field_name}: '{cleaned}'") from exc
+
+    if not parsed_price.is_finite() or parsed_price < 0:
+        raise InvalidEventSearchError(
+            f"{field_name} must be a non-negative number"
+        )
+
+    return parsed_price
+
+
+def search_upcoming_events(
+    db: Session,
+    *,
+    name: Optional[str] = None,
+    venue: Optional[str] = None,
+    category: Optional[str] = None,
+    start_date: Optional[str] = None,
+    end_date: Optional[str] = None,
+    min_price: Optional[str] = None,
+    max_price: Optional[str] = None,
+) -> List[Event]:
+    """Validate search filters, normalize UTC dates, and return matching upcoming events."""
+    parsed_start = _parse_search_datetime(
+        start_date, field_name="start_date", is_end_bound=False
+    )
+    parsed_end = _parse_search_datetime(
+        end_date, field_name="end_date", is_end_bound=True
+    )
+    if parsed_start is not None and parsed_end is not None and parsed_start > parsed_end:
+        raise InvalidEventSearchError("start_date cannot be after end_date")
+
+    parsed_min_price = _parse_search_price(min_price, field_name="min_price")
+    parsed_max_price = _parse_search_price(max_price, field_name="max_price")
+    if (
+        parsed_min_price is not None
+        and parsed_max_price is not None
+        and parsed_min_price > parsed_max_price
+    ):
+        raise InvalidEventSearchError("min_price cannot be greater than max_price")
+
+    current_utc_time = datetime.now(timezone.utc)
+    return event_repository.search_upcoming_events(
+        db,
+        current_time=current_utc_time,
+        name=_normalize_optional_text(name),
+        venue=_normalize_optional_text(venue),
+        category=_normalize_optional_text(category),
+        start_date=parsed_start,
+        end_date=parsed_end,
+        min_price=parsed_min_price,
+        max_price=parsed_max_price,
+    )
+
+
 def update_event(db: Session, event_id: int, update_data: EventUpdate) -> Event:
     """Validate and apply partial or full updates to an existing event."""
     event = _get_event_or_raise(db, event_id)
```

##### B. Untracked New File (`git diff --no-index /dev/null backend/tests/integration/test_event_search.py`)

```diff
diff --git a/backend/tests/integration/test_event_search.py b/backend/tests/integration/test_event_search.py
new file mode 100644
index 0000000..84fafc4
--- /dev/null
+++ b/backend/tests/integration/test_event_search.py
@@ -0,0 +1,945 @@
+from datetime import datetime, timedelta, timezone
+from decimal import Decimal
+
+import pytest
+
+from app.core.security import hash_password
+from app.models.event import Event
+from app.models.user import User, UserRole
+from app.repositories import user_repository
+
+EVENTS_SEARCH_URL = "/api/events/search"
+
+
+def _create_db_user(
+    db_session,
+    *,
+    name: str,
+    email: str,
+    password: str = "StrongPassword123",
+    role: UserRole = UserRole.USER,
+) -> User:
+    """Create a User or Admin directly in the test database."""
+    return user_repository.create_user(
+        db_session,
+        name=name,
+        email=email,
+        hashed_password=hash_password(password),
+        role=role,
+    )
+
+
+def _login_and_get_token(client, email: str, password: str) -> str:
+    """Authenticate via POST /api/auth/login and return the issued JWT."""
+    response = client.post(
+        "/api/auth/login",
+        json={"email": email, "password": password},
+    )
+    assert response.status_code == 200
+    return response.json()["access_token"]
+
+
+def _create_auth_headers(
+    client,
+    db_session,
+    *,
+    email: str,
+    role: UserRole,
+) -> dict:
+    """Create a user with the requested role, log in, and return Bearer headers."""
+    password = "TestPassword123"
+    _create_db_user(
+        db_session,
+        name=f"{role.value} Tester",
+        email=email,
+        password=password,
+        role=role,
+    )
+    token = _login_and_get_token(client, email, password)
+    return {"Authorization": f"Bearer {token}"}
+
+
+def _create_db_event(db_session, **overrides) -> Event:
+    """Persist an Event directly in the test database."""
+    data = {
+        "event_code": "EVT-SEARCH-001",
+        "name": "Seeded Tech Summit",
+        "venue": "Grand Convention Center",
+        "category": "Technology",
+        "event_date": datetime(2099, 6, 15, 18, 0, tzinfo=timezone.utc),
+        "ticket_price": Decimal("75.00"),
+        "total_seats": 200,
+        "available_seats": 150,
+    }
+    data.update(overrides)
+    event = Event(**data)
+    db_session.add(event)
+    db_session.commit()
+    db_session.refresh(event)
+    return event
+
+
+# ---------------------------------------------------------------------------
+# A. Public Access, Empty Results & No-Filter Behaviour
+# ---------------------------------------------------------------------------
+
+
+def test_search_events_public_no_filters_returns_all_upcoming_events(client, db_session):
+    """Unauthenticated GET /api/events/search with no filters returns all upcoming events."""
+    later = _create_db_event(
+        db_session,
+        event_code="EVT-SRCH-LATER",
+        name="Autumn Jazz Festival",
+        venue="Symphony Hall",
+        category="Music",
+        event_date=datetime(2099, 9, 20, 19, 30, tzinfo=timezone.utc),
+        ticket_price=Decimal("120.00"),
+    )
+    earlier = _create_db_event(
+        db_session,
+        event_code="EVT-SRCH-EARLIER",
+        name="Spring AI Expo",
+        venue="Tech Arena",
+        category="Technology",
+        event_date=datetime(2099, 4, 10, 10, 0, tzinfo=timezone.utc),
+        ticket_price=Decimal("50.00"),
+    )
+
+    response = client.get(EVENTS_SEARCH_URL)
+
+    assert response.status_code == 200
+    data = response.json()
+    assert [item["event_code"] for item in data] == [
+        "EVT-SRCH-EARLIER",
+        "EVT-SRCH-LATER",
+    ]
+    assert data[0]["id"] == earlier.id
+    assert data[1]["id"] == later.id
+    assert Decimal(str(data[0]["ticket_price"])) == Decimal("50.00")
+
+
+def test_search_events_accessible_to_authenticated_user_and_admin(client, db_session):
+    """Authenticated regular users and admins should also be able to search events."""
+    _create_db_event(db_session, event_code="EVT-SRCH-AUTH", name="Cloud Summit")
+    user_headers = _create_auth_headers(
+        client, db_session, email="searcher@example.com", role=UserRole.USER
+    )
+    admin_headers = _create_auth_headers(
+        client, db_session, email="adminsearcher@example.com", role=UserRole.ADMIN
+    )
+
+    user_response = client.get(
+        EVENTS_SEARCH_URL, params={"name": "Cloud"}, headers=user_headers
+    )
+    admin_response = client.get(
+        EVENTS_SEARCH_URL, params={"name": "Cloud"}, headers=admin_headers
+    )
+
+    assert user_response.status_code == 200
+    assert [item["event_code"] for item in user_response.json()] == ["EVT-SRCH-AUTH"]
+    assert admin_response.status_code == 200
+    assert [item["event_code"] for item in admin_response.json()] == ["EVT-SRCH-AUTH"]
+
+
+def test_search_events_returns_empty_list_when_database_has_no_events(client):
+    """GET /api/events/search should return 200 and [] when no events exist."""
+    response = client.get(EVENTS_SEARCH_URL)
+
+    assert response.status_code == 200
+    assert response.json() == []
+
+
+def test_search_events_returns_empty_list_when_no_events_match(client, db_session):
+    """GET /api/events/search should return 200 and [] when filters match nothing."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-NOMATCH-1",
+        name="Classical Evening",
+        venue="Opera House",
+        category="Music",
+        ticket_price=Decimal("90.00"),
+    )
+
+    response = client.get(
+        EVENTS_SEARCH_URL,
+        params={"name": "Robotics", "category": "Technology"},
+    )
+
+    assert response.status_code == 200
+    assert response.json() == []
+
+
+# ---------------------------------------------------------------------------
+# B. Text Search & Filtering (Name, Venue, Category)
+# ---------------------------------------------------------------------------
+
+
+def test_search_events_by_name_exact_and_partial_match(client, db_session):
+    """Name search should support both exact and partial substring matches."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-NAME-1",
+        name="Python Summit",
+        event_date=datetime(2099, 5, 1, 10, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-NAME-2",
+        name="Global Cloud Summit 2099",
+        event_date=datetime(2099, 5, 2, 10, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-NAME-3",
+        name="Jazz Night",
+        event_date=datetime(2099, 5, 3, 10, 0, tzinfo=timezone.utc),
+    )
+
+    exact_response = client.get(EVENTS_SEARCH_URL, params={"name": "Python Summit"})
+    assert exact_response.status_code == 200
+    assert [item["event_code"] for item in exact_response.json()] == ["EVT-NAME-1"]
+
+    partial_response = client.get(EVENTS_SEARCH_URL, params={"name": "Summit"})
+    assert partial_response.status_code == 200
+    assert [item["event_code"] for item in partial_response.json()] == [
+        "EVT-NAME-1",
+        "EVT-NAME-2",
+    ]
+
+
+def test_search_events_by_name_is_case_insensitive(client, db_session):
+    """Name search must be case-insensitive."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-CASE-1",
+        name="Acoustic Jazz Night",
+        event_date=datetime(2099, 5, 10, 20, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-CASE-2",
+        name="JAZZ & Blues Gala",
+        event_date=datetime(2099, 5, 11, 20, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-CASE-3",
+        name="Rock Marathon",
+        event_date=datetime(2099, 5, 12, 20, 0, tzinfo=timezone.utc),
+    )
+
+    response = client.get(EVENTS_SEARCH_URL, params={"name": "jAzZ"})
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == [
+        "EVT-CASE-1",
+        "EVT-CASE-2",
+    ]
+
+
+def test_search_events_by_venue_partial_and_case_insensitive(client, db_session):
+    """Venue filter should match partial strings case-insensitively."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-VEN-1",
+        venue="City Arena",
+        event_date=datetime(2099, 5, 10, 18, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-VEN-2",
+        venue="Metro Sports Arena North",
+        event_date=datetime(2099, 5, 11, 18, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-VEN-3",
+        venue="Grand Theater",
+        event_date=datetime(2099, 5, 12, 18, 0, tzinfo=timezone.utc),
+    )
+
+    response = client.get(EVENTS_SEARCH_URL, params={"venue": "arena"})
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == [
+        "EVT-VEN-1",
+        "EVT-VEN-2",
+    ]
+
+
+def test_search_events_by_category_partial_and_case_insensitive(client, db_session):
+    """Category filter should match partial strings case-insensitively."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-CAT-1",
+        category="Music",
+        event_date=datetime(2099, 5, 10, 18, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-CAT-2",
+        category="Live Musicals",
+        event_date=datetime(2099, 5, 11, 18, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-CAT-3",
+        category="Technology",
+        event_date=datetime(2099, 5, 12, 18, 0, tzinfo=timezone.utc),
+    )
+
+    response = client.get(EVENTS_SEARCH_URL, params={"category": "MUS"})
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == [
+        "EVT-CAT-1",
+        "EVT-CAT-2",
+    ]
+
+
+# ---------------------------------------------------------------------------
+# C. Date Range Filtering & Boundary Conditions
+# ---------------------------------------------------------------------------
+
+
+def test_search_events_by_date_range_start_end_and_both(client, db_session):
+    """start_date and end_date should filter events individually and together."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-DATE-1",
+        event_date=datetime(2099, 3, 1, 12, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-DATE-2",
+        event_date=datetime(2099, 6, 15, 12, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-DATE-3",
+        event_date=datetime(2099, 10, 1, 12, 0, tzinfo=timezone.utc),
+    )
+
+    start_only = client.get(
+        EVENTS_SEARCH_URL,
+        params={"start_date": "2099-06-01T00:00:00Z"},
+    )
+    assert start_only.status_code == 200
+    assert [item["event_code"] for item in start_only.json()] == [
+        "EVT-DATE-2",
+        "EVT-DATE-3",
+    ]
+
+    end_only = client.get(
+        EVENTS_SEARCH_URL,
+        params={"end_date": "2099-07-01T00:00:00Z"},
+    )
+    assert end_only.status_code == 200
+    assert [item["event_code"] for item in end_only.json()] == [
+        "EVT-DATE-1",
+        "EVT-DATE-2",
+    ]
+
+    both_bounds = client.get(
+        EVENTS_SEARCH_URL,
+        params={
+            "start_date": "2099-06-01T00:00:00Z",
+            "end_date": "2099-07-01T00:00:00Z",
+        },
+    )
+    assert both_bounds.status_code == 200
+    assert [item["event_code"] for item in both_bounds.json()] == ["EVT-DATE-2"]
+
+
+def test_search_events_date_range_boundaries_are_inclusive(client, db_session):
+    """Events exactly on start_date or end_date must be included in results."""
+    start_dt = datetime(2099, 6, 10, 15, 0, 0, tzinfo=timezone.utc)
+    end_dt = datetime(2099, 6, 20, 18, 0, 0, tzinfo=timezone.utc)
+
+    _create_db_event(
+        db_session,
+        event_code="EVT-BEFORE-START",
+        event_date=start_dt - timedelta(seconds=1),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-ON-START",
+        event_date=start_dt,
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-ON-END",
+        event_date=end_dt,
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-AFTER-END",
+        event_date=end_dt + timedelta(seconds=1),
+    )
+
+    response = client.get(
+        EVENTS_SEARCH_URL,
+        params={
+            "start_date": "2099-06-10T15:00:00Z",
+            "end_date": "2099-06-20T18:00:00Z",
+        },
+    )
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == [
+        "EVT-ON-START",
+        "EVT-ON-END",
+    ]
+
+
+def test_search_events_date_range_normalizes_non_utc_timezone_offsets(client, db_session):
+    """Non-UTC timezone offsets in date filters must be converted to UTC accurately."""
+    # 2099-06-10T10:00:00+05:30 == 2099-06-10T04:30:00Z
+    _create_db_event(
+        db_session,
+        event_code="EVT-TZ-OUT",
+        event_date=datetime(2099, 6, 10, 4, 29, 59, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-TZ-IN",
+        event_date=datetime(2099, 6, 10, 4, 30, 0, tzinfo=timezone.utc),
+    )
+
+    response = client.get(
+        EVENTS_SEARCH_URL,
+        params={"start_date": "2099-06-10T10:00:00+05:30"},
+    )
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == ["EVT-TZ-IN"]
+
+
+def test_search_events_supports_date_only_query_boundaries(client, db_session):
+    """Date-only YYYY-MM-DD filters should span start-of-day to end-of-day inclusively."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-DAY-BEFORE",
+        event_date=datetime(2099, 6, 9, 23, 59, 59, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-DAY-START",
+        event_date=datetime(2099, 6, 10, 0, 0, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-DAY-END",
+        event_date=datetime(2099, 6, 12, 23, 59, 59, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-DAY-AFTER",
+        event_date=datetime(2099, 6, 13, 0, 0, 0, tzinfo=timezone.utc),
+    )
+
+    response = client.get(
+        EVENTS_SEARCH_URL,
+        params={"start_date": "2099-06-10", "end_date": "2099-06-12"},
+    )
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == [
+        "EVT-DAY-START",
+        "EVT-DAY-END",
+    ]
+
+
+# ---------------------------------------------------------------------------
+# D. Price Filtering & Boundary Conditions
+# ---------------------------------------------------------------------------
+
+
+def test_search_events_by_min_price_inclusive(client, db_session):
+    """min_price filter should return events with ticket_price >= min_price."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-PRICE-LOW",
+        ticket_price=Decimal("49.99"),
+        event_date=datetime(2099, 5, 1, 10, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-PRICE-EXACT",
+        ticket_price=Decimal("50.00"),
+        event_date=datetime(2099, 5, 2, 10, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-PRICE-HIGH",
+        ticket_price=Decimal("125.00"),
+        event_date=datetime(2099, 5, 3, 10, 0, tzinfo=timezone.utc),
+    )
+
+    response = client.get(EVENTS_SEARCH_URL, params={"min_price": "50.00"})
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == [
+        "EVT-PRICE-EXACT",
+        "EVT-PRICE-HIGH",
+    ]
+
+
+def test_search_events_by_max_price_inclusive(client, db_session):
+    """max_price filter should return events with ticket_price <= max_price."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-PRICE-FREE",
+        ticket_price=Decimal("0.00"),
+        event_date=datetime(2099, 5, 1, 10, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-PRICE-CAP",
+        ticket_price=Decimal("100.00"),
+        event_date=datetime(2099, 5, 2, 10, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-PRICE-OVER",
+        ticket_price=Decimal("100.01"),
+        event_date=datetime(2099, 5, 3, 10, 0, tzinfo=timezone.utc),
+    )
+
+    response = client.get(EVENTS_SEARCH_URL, params={"max_price": "100.00"})
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == [
+        "EVT-PRICE-FREE",
+        "EVT-PRICE-CAP",
+    ]
+
+
+def test_search_events_by_price_range_and_equal_bounds(client, db_session):
+    """Combining min_price and max_price should filter inclusively, including equal bounds."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-P1",
+        ticket_price=Decimal("25.00"),
+        event_date=datetime(2099, 5, 1, 10, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-P2",
+        ticket_price=Decimal("50.00"),
+        event_date=datetime(2099, 5, 2, 10, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-P3",
+        ticket_price=Decimal("75.00"),
+        event_date=datetime(2099, 5, 3, 10, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-P4",
+        ticket_price=Decimal("100.00"),
+        event_date=datetime(2099, 5, 4, 10, 0, tzinfo=timezone.utc),
+    )
+
+    range_response = client.get(
+        EVENTS_SEARCH_URL, params={"min_price": "50.00", "max_price": "75.00"}
+    )
+    assert range_response.status_code == 200
+    assert [item["event_code"] for item in range_response.json()] == [
+        "EVT-P2",
+        "EVT-P3",
+    ]
+
+    exact_response = client.get(
+        EVENTS_SEARCH_URL, params={"min_price": "50.00", "max_price": "50.00"}
+    )
+    assert exact_response.status_code == 200
+    assert [item["event_code"] for item in exact_response.json()] == ["EVT-P2"]
+
+
+# ---------------------------------------------------------------------------
+# E. Combined Filters, Empty Filters, Ordering & Upcoming-Only Behaviour
+# ---------------------------------------------------------------------------
+
+
+def test_search_events_combined_filters_use_and_logic(client, db_session):
+    """All supplied filters must be combined with AND logic."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-MATCH-ALL",
+        name="Indie Rock Live",
+        venue="Central Hall",
+        category="Music",
+        event_date=datetime(2099, 7, 15, 20, 0, tzinfo=timezone.utc),
+        ticket_price=Decimal("80.00"),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-MISS-NAME",
+        name="Pop Extravaganza",
+        venue="Central Hall",
+        category="Music",
+        event_date=datetime(2099, 7, 15, 20, 0, tzinfo=timezone.utc),
+        ticket_price=Decimal("80.00"),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-MISS-VENUE",
+        name="Indie Rock Live",
+        venue="Riverside Park",
+        category="Music",
+        event_date=datetime(2099, 7, 15, 20, 0, tzinfo=timezone.utc),
+        ticket_price=Decimal("80.00"),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-MISS-CATEGORY",
+        name="Indie Rock Live",
+        venue="Central Hall",
+        category="Comedy",
+        event_date=datetime(2099, 7, 15, 20, 0, tzinfo=timezone.utc),
+        ticket_price=Decimal("80.00"),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-MISS-DATE",
+        name="Indie Rock Live",
+        venue="Central Hall",
+        category="Music",
+        event_date=datetime(2099, 8, 1, 20, 0, tzinfo=timezone.utc),
+        ticket_price=Decimal("80.00"),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-MISS-PRICE",
+        name="Indie Rock Live",
+        venue="Central Hall",
+        category="Music",
+        event_date=datetime(2099, 7, 15, 20, 0, tzinfo=timezone.utc),
+        ticket_price=Decimal("150.00"),
+    )
+
+    response = client.get(
+        EVENTS_SEARCH_URL,
+        params={
+            "name": "rock",
+            "venue": "central",
+            "category": "music",
+            "start_date": "2099-07-01T00:00:00Z",
+            "end_date": "2099-07-31T23:59:59Z",
+            "min_price": "50.00",
+            "max_price": "100.00",
+        },
+    )
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == ["EVT-MATCH-ALL"]
+
+
+def test_search_events_empty_and_whitespace_filters_do_not_restrict_results(
+    client, db_session
+):
+    """Empty or whitespace-only query parameters must not restrict search results."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-EMPTY-1",
+        name="Event One",
+        event_date=datetime(2099, 5, 1, 10, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-EMPTY-2",
+        name="Event Two",
+        event_date=datetime(2099, 5, 2, 10, 0, tzinfo=timezone.utc),
+    )
+
+    empty_params_response = client.get(
+        EVENTS_SEARCH_URL,
+        params={
+            "name": "",
+            "venue": "",
+            "category": "",
+            "start_date": "",
+            "end_date": "",
+            "min_price": "",
+            "max_price": "",
+        },
+    )
+    assert empty_params_response.status_code == 200
+    assert [item["event_code"] for item in empty_params_response.json()] == [
+        "EVT-EMPTY-1",
+        "EVT-EMPTY-2",
+    ]
+
+    whitespace_params_response = client.get(
+        EVENTS_SEARCH_URL,
+        params={"name": "   ", "venue": "  ", "category": "\t"},
+    )
+    assert whitespace_params_response.status_code == 200
+    assert [item["event_code"] for item in whitespace_params_response.json()] == [
+        "EVT-EMPTY-1",
+        "EVT-EMPTY-2",
+    ]
+
+
+def test_search_events_excludes_past_and_current_events_even_when_matching(
+    client, db_session
+):
+    """Past and current events must be excluded even if they match all search filters."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-PAST-MATCH",
+        name="Annual Tech Conf",
+        venue="Main Hall",
+        category="Technology",
+        event_date=datetime(2020, 1, 10, 10, 0, tzinfo=timezone.utc),
+        ticket_price=Decimal("50.00"),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-NOW-MATCH",
+        name="Annual Tech Conf",
+        venue="Main Hall",
+        category="Technology",
+        event_date=datetime.now(timezone.utc),
+        ticket_price=Decimal("50.00"),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-FUTURE-MATCH",
+        name="Annual Tech Conf",
+        venue="Main Hall",
+        category="Technology",
+        event_date=datetime(2099, 11, 10, 10, 0, tzinfo=timezone.utc),
+        ticket_price=Decimal("50.00"),
+    )
+
+    response = client.get(
+        EVENTS_SEARCH_URL,
+        params={
+            "name": "Annual Tech",
+            "start_date": "2019-01-01T00:00:00Z",
+        },
+    )
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == ["EVT-FUTURE-MATCH"]
+
+
+def test_search_events_returns_results_in_chronological_order(client, db_session):
+    """Search results must be sorted chronologically by event_date asc, then id asc."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-ORD-3",
+        name="Festival Day 3",
+        event_date=datetime(2099, 8, 3, 18, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-ORD-1A",
+        name="Festival Day 1 Morning",
+        event_date=datetime(2099, 8, 1, 9, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-ORD-1B",
+        name="Festival Day 1 Morning Encore",
+        event_date=datetime(2099, 8, 1, 9, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-ORD-2",
+        name="Festival Day 2",
+        event_date=datetime(2099, 8, 2, 14, 0, tzinfo=timezone.utc),
+    )
+
+    response = client.get(EVENTS_SEARCH_URL, params={"name": "Festival"})
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == [
+        "EVT-ORD-1A",
+        "EVT-ORD-1B",
+        "EVT-ORD-2",
+        "EVT-ORD-3",
+    ]
+
+
+# ---------------------------------------------------------------------------
+# F. Validation Errors (Invalid Dates & Price Ranges)
+# ---------------------------------------------------------------------------
+
+
+@pytest.mark.parametrize(
+    "invalid_params",
+    [
+        {"start_date": "not-a-date"},
+        {"end_date": "2099-13-45T00:00:00Z"},
+        {"start_date": "2099/06/01"},
+        {
+            "start_date": "2099-07-10T00:00:00Z",
+            "end_date": "2099-07-01T00:00:00Z",
+        },
+    ],
+)
+def test_search_events_rejects_invalid_date_inputs(client, invalid_params):
+    """Malformed date values or start_date > end_date must return 422."""
+    response = client.get(EVENTS_SEARCH_URL, params=invalid_params)
+
+    assert response.status_code == 422
+
+
+def test_search_events_rejects_min_price_greater_than_max_price(client):
+    """min_price greater than max_price must return a 422 validation error."""
+    response = client.get(
+        EVENTS_SEARCH_URL,
+        params={"min_price": "150.00", "max_price": "50.00"},
+    )
+
+    assert response.status_code == 422
+
+
+@pytest.mark.parametrize(
+    "invalid_params",
+    [
+        {"min_price": "-1.00"},
+        {"max_price": "-0.01"},
+        {"min_price": "not-a-price"},
+        {"max_price": "free"},
+    ],
+)
+def test_search_events_rejects_invalid_or_negative_price_inputs(client, invalid_params):
+    """Negative or non-numeric price query parameters must return 422."""
+    response = client.get(EVENTS_SEARCH_URL, params=invalid_params)
+
+    assert response.status_code == 422
+
+
+# ---------------------------------------------------------------------------
+# G. Wildcard Escaping & Special Characters
+# ---------------------------------------------------------------------------
+
+
+def test_search_events_treats_percent_as_literal_not_wildcard(client, db_session):
+    """Literal '%' in search text must not match arbitrary characters as a SQL wildcard."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-PCT-LITERAL",
+        name="100% Live Concert",
+        event_date=datetime(2099, 6, 1, 18, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-PCT-OTHER",
+        name="1000 Live Concert",
+        event_date=datetime(2099, 6, 2, 18, 0, tzinfo=timezone.utc),
+    )
+
+    by_prefix = client.get(EVENTS_SEARCH_URL, params={"name": "100%"})
+    assert by_prefix.status_code == 200
+    assert [item["event_code"] for item in by_prefix.json()] == ["EVT-PCT-LITERAL"]
+
+    by_char = client.get(EVENTS_SEARCH_URL, params={"name": "%"})
+    assert by_char.status_code == 200
+    assert [item["event_code"] for item in by_char.json()] == ["EVT-PCT-LITERAL"]
+
+
+def test_search_events_treats_underscore_as_literal_not_wildcard(client, db_session):
+    """Literal '_' in search text must not act as a single-character SQL wildcard."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-UND-LITERAL",
+        name="Jazz_Night_2099",
+        event_date=datetime(2099, 6, 1, 18, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-UND-SPACE",
+        name="Jazz Night 2099",
+        event_date=datetime(2099, 6, 2, 18, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-UND-CHAR",
+        name="JazzXNightX2099",
+        event_date=datetime(2099, 6, 3, 18, 0, tzinfo=timezone.utc),
+    )
+
+    response = client.get(EVENTS_SEARCH_URL, params={"name": "Jazz_Night"})
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == ["EVT-UND-LITERAL"]
+
+
+def test_search_events_treats_backslash_as_literal_not_escape(client, db_session):
+    """Literal backslashes in search text must match literally without breaking escaping."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-BS-LITERAL",
+        name=r"Rock \ Roll Gala",
+        event_date=datetime(2099, 6, 1, 18, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-BS-SPACE",
+        name="Rock   Roll Gala",
+        event_date=datetime(2099, 6, 2, 18, 0, tzinfo=timezone.utc),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-BS-PCT",
+        name="Rock % Roll Gala",
+        event_date=datetime(2099, 6, 3, 18, 0, tzinfo=timezone.utc),
+    )
+
+    response = client.get(EVENTS_SEARCH_URL, params={"name": r"Rock \ Roll"})
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == ["EVT-BS-LITERAL"]
+
+
+def test_search_events_combined_filters_with_special_characters(client, db_session):
+    """Combined AND filters must handle %, _, and backslash literally across text fields."""
+    _create_db_event(
+        db_session,
+        event_code="EVT-SPEC-MATCH",
+        name=r"50% Off_VIP\Pass",
+        venue=r"Hall_A\Main",
+        category="VIP_100%",
+        event_date=datetime(2099, 7, 10, 18, 0, tzinfo=timezone.utc),
+        ticket_price=Decimal("45.00"),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-SPEC-WILDCARD-TRAP",
+        name="500 OffXVIPXPass",
+        venue="HallXAXMain",
+        category="VIPX1000",
+        event_date=datetime(2099, 7, 10, 18, 0, tzinfo=timezone.utc),
+        ticket_price=Decimal("45.00"),
+    )
+    _create_db_event(
+        db_session,
+        event_code="EVT-SPEC-PRICE-MISS",
+        name=r"50% Off_VIP\Pass",
+        venue=r"Hall_A\Main",
+        category="VIP_100%",
+        event_date=datetime(2099, 7, 10, 18, 0, tzinfo=timezone.utc),
+        ticket_price=Decimal("90.00"),
+    )
+
+    response = client.get(
+        EVENTS_SEARCH_URL,
+        params={
+            "name": r"50% off_vip\pass",
+            "venue": r"hall_a\main",
+            "category": "vip_100%",
+            "start_date": "2099-07-01",
+            "end_date": "2099-07-31",
+            "min_price": "40.00",
+            "max_price": "50.00",
+        },
+    )
+
+    assert response.status_code == 200
+    assert [item["event_code"] for item in response.json()] == ["EVT-SPEC-MATCH"]
```

---

## User (Step 92 — 2026-12-12T03:54:47Z)

Phase 4 Event Search & Filtering has received final approval.
Now commit and push Phase 4.
Before committing
Run the complete backend test suite:
./venv/bin/pytest -v
Run git diff --check.
Confirm all 263 tests pass.
Stage ONLY these four files:
backend/app/repositories/event_repository.py
backend/app/services/event_service.py
backend/app/routes/events.py
backend/tests/integration/test_event_search.py
Commit
Use this commit message:
feat: add event search and filtering
Include the required AI co-author trailer:
Co-authored-by: ChatGPT [AI@users.noreply.github.com](mailto:AI@users.noreply.github.com)
Ensure there are two blank lines before the co-author trailer.
Push and verify
Push to origin main.
Run git status.
Run git log -1 --format='%h %s%n%b'.
Confirm the branch is up to date and the working tree is clean.
Confirm the commit contains exactly the four intended files.
Do not begin Phase 5.
Provide the final commit hash, push result, test count, and working-tree status.

---

## Assistant (Step 97 — 2026-12-12T03:55:04Z | `gemini-4-hydrogen-high`)

Waiting for the complete backend test suite (`./venv/bin/pytest -v`) to finish before staging, committing, and pushing Phase 4.

---

## Assistant (Step 114 — 2026-12-12T03:57:07Z | `gemini-4-hydrogen-high`)

Phase 4 (**Event Search & Filtering**) has been committed and pushed to `origin main`.

### Summary

- **Pre-commit Verification**
  - `./venv/bin/pytest -v` (in `backend/`): **263 passed in 20.19s** (0 failed, 0 skipped)
  - `git diff --check`: exited with code `0`

- **Commit Details**
  - **Commit hash**: `16dfba8`
  - **`git log -1 --format='%h %s%n%b'`**:
    ```text
    16dfba8 feat: add event search and filtering
    Co-authored-by: ChatGPT <AI@users.noreply.github.com>
    ```
    (Verified via `git cat-file -p HEAD` that the raw commit message has two blank lines before `Co-authored-by: ChatGPT <AI@users.noreply.github.com>`.)
  - **Files included in commit** (`git diff-tree --no-commit-id --name-only -r HEAD`):
    - [event_repository.py](file:///Users/aarohisharma/Eventis/backend/app/repositories/event_repository.py)
    - [events.py](file:///Users/aarohisharma/Eventis/backend/app/routes/events.py)
    - [event_service.py](file:///Users/aarohisharma/Eventis/backend/app/services/event_service.py)
    - [test_event_search.py](file:///Users/aarohisharma/Eventis/backend/tests/integration/test_event_search.py)

- **Push & Working-Tree Status**
  - `git push origin main`: succeeded (`fc10ff4..16dfba8  main -> main` to `https://github.com/aarohi2004sharma-dev/Eventis.git`)
  - `git status`:
    ```text
    On branch main
    Your branch is up to date with 'origin/main'.

    nothing to commit, working tree clean
    ```

Phase 5 has not been started.

---
