import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AlertBanner from "../components/AlertBanner.jsx";
import { EventArtworkBanner, SeatAvailabilityBar } from "../components/EventVisuals.jsx";
import { eventsApi } from "../api/client.js";
import { useAuth } from "../context/AuthContext.jsx";
import { formatEventDate, formatPrice } from "../utils/formatters.js";

const FILTER_FIELDS = [
  { key: "name", id: "filter-name", label: "Event Name", type: "text", placeholder: "e.g. Jazz Festival" },
  { key: "venue", id: "filter-venue", label: "Venue", type: "text", placeholder: "e.g. Blue Note" },
  { key: "category", id: "filter-category", label: "Category", type: "text", placeholder: "e.g. Music" },
  { key: "start_date", id: "filter-start-date", label: "Start Date", type: "date" },
  { key: "end_date", id: "filter-end-date", label: "End Date", type: "date" },
  { key: "min_price", id: "filter-min-price", label: "Min Price (₹)", type: "number", min: "0", step: "0.01", placeholder: "0" },
  { key: "max_price", id: "filter-max-price", label: "Max Price (₹)", type: "number", min: "0", step: "0.01", placeholder: "5000" },
];

const EMPTY_FILTERS = {
  name: "",
  venue: "",
  category: "",
  start_date: "",
  end_date: "",
  min_price: "",
  max_price: "",
};

function hasActiveFilters(filters) {
  return Object.values(filters).some((value) => value.trim() !== "");
}

function validateSearchFilters(filters) {
  const minPriceRaw = filters.min_price.trim();
  const maxPriceRaw = filters.max_price.trim();

  const minPrice = minPriceRaw ? Number(minPriceRaw) : null;
  const maxPrice = maxPriceRaw ? Number(maxPriceRaw) : null;

  if (
    (minPrice !== null && (!Number.isFinite(minPrice) || minPrice < 0)) ||
    (maxPrice !== null && (!Number.isFinite(maxPrice) || maxPrice < 0))
  ) {
    return "Price filters must be non-negative numbers.";
  }

  if (minPrice !== null && maxPrice !== null && minPrice > maxPrice) {
    return "Minimum price cannot exceed maximum price.";
  }

  const startDate = filters.start_date.trim();
  const endDate = filters.end_date.trim();
  if (startDate && endDate && startDate > endDate) {
    return "Start date cannot be after end date.";
  }

  return "";
}

export default function EventsPage() {
  const { user } = useAuth();
  const [events, setEvents] = useState([]);
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [searchActive, setSearchActive] = useState(false);

  const loadUpcomingEvents = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await eventsApi.listUpcoming();
      setEvents(Array.isArray(data) ? data : []);
      setSearchActive(false);
    } catch (err) {
      setError(err?.message || "Failed to load upcoming events.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUpcomingEvents();
  }, [loadUpcomingEvents]);

  function handleFilterChange(field, value) {
    setFilters((prev) => ({ ...prev, [field]: value }));
  }

  async function handleSearchSubmit(event) {
    event.preventDefault();
    setError("");

    if (!hasActiveFilters(filters)) {
      await loadUpcomingEvents();
      return;
    }

    const filterValidationError = validateSearchFilters(filters);
    if (filterValidationError) {
      setError(filterValidationError);
      return;
    }

    setLoading(true);
    try {
      const data = await eventsApi.search(filters);
      setEvents(Array.isArray(data) ? data : []);
      setSearchActive(true);
    } catch (err) {
      setError(err?.message || "Invalid search filters. Please review your entries.");
    } finally {
      setLoading(false);
    }
  }

  async function handleResetFilters() {
    setFilters(EMPTY_FILTERS);
    await loadUpcomingEvents();
  }

  return (
    <div className="space-y-8">
      <section className="relative overflow-hidden rounded-3xl border border-butter bg-butter/55 px-6 py-8 shadow-xs sm:px-8 sm:py-10">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-10 -top-10 h-36 w-36 rounded-full bg-yellow/35"
        />
        <div className="relative flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
          <div className="max-w-2xl">
            <span className="inline-flex items-center gap-2 rounded-full bg-yellow/75 px-3 py-1 text-xs font-semibold text-ink">
              {user ? "User Dashboard" : "Upcoming Experiences"}
            </span>
            <h1 className="mt-3 text-3xl font-bold tracking-tight text-ink sm:text-4xl">
              Discover live events worth showing up for
            </h1>
            <p className="mt-2 text-sm text-ink/80 sm:text-base">
              {user
                ? `Signed in as ${user.email}. Browse upcoming events, filter by details, and book seats instantly.`
                : "Browse upcoming concerts, conferences, and community gatherings with real-time seat availability."}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5 self-start md:self-auto">
            <span className="inline-flex items-center rounded-full bg-mint px-3.5 py-1.5 text-xs font-semibold text-ink shadow-2xs">
              Instant Seat Reservation
            </span>
            {user ? (
              <Link
                to="/my-bookings"
                className="inline-flex items-center rounded-xl border border-border bg-surface px-4 py-2 text-xs font-semibold text-ink shadow-2xs transition-colors hover:bg-butter/70"
              >
                View My Bookings
              </Link>
            ) : null}
          </div>
        </div>
      </section>

      <section
        aria-label="Search and filter events"
        className="rounded-2xl border border-border bg-surface p-5 shadow-xs sm:p-6"
      >
        <div className="mb-4 flex items-center justify-between gap-2 border-b border-border/70 pb-3">
          <h2 className="text-sm font-bold tracking-tight text-ink">Search &amp; Filter Events</h2>
          <span className="text-xs text-muted">Filter by name, venue, category, date, or price</span>
        </div>

        <form onSubmit={handleSearchSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {FILTER_FIELDS.map(({ key, id, label, type, placeholder, min, step }) => (
              <div key={key}>
                <label
                  htmlFor={id}
                  className="block text-xs font-semibold uppercase tracking-wide text-muted"
                >
                  {label}
                </label>
                <input
                  id={id}
                  type={type}
                  min={min}
                  step={step}
                  value={filters[key]}
                  onChange={(e) => handleFilterChange(key, e.target.value)}
                  placeholder={placeholder}
                  className="mt-1.5 w-full rounded-xl border border-border bg-bg px-3 py-2 text-sm text-ink transition-colors placeholder:text-muted focus:border-coral focus:bg-surface focus:outline-none"
                />
              </div>
            ))}

            <div className="flex items-end gap-2">
              <button
                type="submit"
                disabled={loading}
                className="flex-1 rounded-xl bg-coral px-4 py-2.5 text-sm font-semibold text-white shadow-2xs transition-all hover:opacity-90 active:scale-[0.99] disabled:cursor-not-allowed disabled:bg-disabled disabled:text-muted cursor-pointer"
              >
                Apply Filters
              </button>
              <button
                type="button"
                onClick={handleResetFilters}
                disabled={loading}
                className="rounded-xl border border-border bg-bg px-3.5 py-2.5 text-sm font-medium text-ink transition-colors hover:bg-butter/50 disabled:cursor-not-allowed cursor-pointer"
              >
                Reset
              </button>
            </div>
          </div>
        </form>
      </section>

      <AlertBanner
        variant="error"
        className="rounded-2xl px-5 py-4"
        action={
          error ? (
            <button
              type="button"
              onClick={loadUpcomingEvents}
              className="rounded-lg bg-coral px-3 py-1.5 text-xs font-semibold text-white cursor-pointer"
            >
              Reload Events
            </button>
          ) : null
        }
      >
        {error}
      </AlertBanner>

      <section aria-label="Upcoming events">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-xl font-bold text-ink">
            {searchActive ? "Matching Events" : "Upcoming Events"}
          </h2>
          {!loading ? (
            <span aria-live="polite" className="text-sm text-muted">
              {events.length} {events.length === 1 ? "event" : "events"}
            </span>
          ) : null}
        </div>

        {loading ? (
          <div className="space-y-4">
            <p role="status" className="sr-only">
              Loading upcoming events...
            </p>
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3" aria-busy="true">
              {[1, 2, 3].map((item) => (
                <div
                  key={item}
                  className="overflow-hidden rounded-2xl border border-border bg-surface shadow-xs"
                >
                  <div className="h-12 animate-pulse bg-butter/60" />
                  <div className="space-y-3 p-6">
                    <div className="h-6 w-3/4 animate-pulse rounded bg-border" />
                    <div className="h-4 w-1/2 animate-pulse rounded bg-border" />
                    <div className="h-4 w-2/3 animate-pulse rounded bg-border" />
                    <div className="mt-6 h-10 w-full animate-pulse rounded-xl bg-border" />
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : events.length === 0 ? (
          <div className="rounded-2xl border border-border bg-surface px-6 py-12 text-center shadow-xs">
            <div
              aria-hidden="true"
              className="mx-auto mb-3 inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-butter/80 text-coral"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-6 w-6">
                <circle cx="11" cy="11" r="7" />
                <path d="M21 21l-4.35-4.35" strokeLinecap="round" />
              </svg>
            </div>
            <p className="text-base font-semibold text-ink">
              {searchActive
                ? "No upcoming events match your search filters."
                : "No upcoming events are currently scheduled."}
            </p>
            <p className="mt-1 text-sm text-muted">
              {searchActive
                ? "Try broadening your date range, price range, or keywords."
                : "Check back soon for newly announced events."}
            </p>
            {searchActive ? (
              <button
                type="button"
                onClick={handleResetFilters}
                className="mt-4 rounded-xl bg-coral px-4 py-2 text-sm font-semibold text-white shadow-2xs transition-opacity hover:opacity-90 cursor-pointer"
              >
                Show All Upcoming Events
              </button>
            ) : null}
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
            {events.map((eventItem) => {
              const soldOut = eventItem.available_seats <= 0;
              return (
                <article
                  key={eventItem.id}
                  className="flex flex-col justify-between overflow-hidden rounded-2xl border border-border bg-surface shadow-xs transition-all duration-200 hover:border-yellow hover:shadow-md motion-safe:hover:-translate-y-0.5"
                >
                  <div>
                    <EventArtworkBanner
                      category={eventItem.category}
                      eventCode={eventItem.event_code}
                      compact
                    />

                    <div className="p-6 pb-0">
                      <h3 className="text-lg font-bold leading-snug text-ink">
                        {eventItem.name}
                      </h3>

                      <dl className="mt-3 space-y-2 text-sm text-muted">
                        <div className="flex items-start justify-between gap-2">
                          <dt className="font-medium text-ink/70">Venue</dt>
                          <dd className="text-right text-ink">{eventItem.venue}</dd>
                        </div>
                        <div className="flex items-start justify-between gap-2">
                          <dt className="font-medium text-ink/70">Date</dt>
                          <dd className="text-right tabular-nums text-ink">
                            {formatEventDate(eventItem.event_date)}
                          </dd>
                        </div>
                      </dl>
                    </div>
                  </div>

                  <div className="mt-5 p-6 pt-4">
                    <div className="space-y-2.5 border-t border-border pt-4">
                      <div className="flex items-center justify-between gap-3">
                        <div>
                          <p className="text-xs uppercase tracking-wide text-muted">
                            Price
                          </p>
                          <p className="text-lg font-bold tabular-nums text-ink">
                            {formatPrice(eventItem.ticket_price)}
                          </p>
                        </div>
                        <span
                          className={`rounded-full px-3 py-1 text-xs font-semibold tabular-nums ${
                            soldOut
                              ? "bg-border text-muted"
                              : "bg-mint/45 text-ink"
                          }`}
                        >
                          {soldOut
                            ? "Sold Out"
                            : `${eventItem.available_seats} / ${eventItem.total_seats} seats`}
                        </span>
                      </div>

                      <SeatAvailabilityBar
                        availableSeats={eventItem.available_seats}
                        totalSeats={eventItem.total_seats}
                      />

                      <Link
                        to={`/events/${eventItem.id}`}
                        state={{ event: eventItem }}
                        className="mt-2 inline-flex w-full items-center justify-center rounded-xl bg-coral px-4 py-2.5 text-sm font-semibold text-white shadow-2xs transition-all hover:opacity-90 active:scale-[0.99]"
                      >
                        View Details
                      </Link>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
