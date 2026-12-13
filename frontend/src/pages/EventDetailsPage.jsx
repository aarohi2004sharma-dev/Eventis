import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import AlertBanner from "../components/AlertBanner.jsx";
import { EventArtworkBanner, SeatAvailabilityBar } from "../components/EventVisuals.jsx";
import { bookingsApi, eventsApi } from "../api/client.js";
import { useAuth } from "../context/AuthContext.jsx";
import {
  calculateTotalPrice,
  formatEventDate,
  formatPrice,
  isEventInPast,
  parseTicketQuantity,
} from "../utils/formatters.js";

export default function EventDetailsPage() {
  const { eventId } = useParams();
  const location = useLocation();
  const { isAuthenticated, user } = useAuth();
  const isAdmin = user?.role === "Admin";
  const backPath = isAdmin ? "/admin" : isAuthenticated ? "/dashboard" : "/";
  const backLinkLabel = isAdmin ? "Back to Admin Dashboard" : "Back to Upcoming Events";

  const initialEvent =
    location.state?.event && Number(location.state.event.id) === Number(eventId)
      ? location.state.event
      : null;

  const [event, setEvent] = useState(initialEvent);
  const [loading, setLoading] = useState(!initialEvent);
  const [loadError, setLoadError] = useState("");

  const [ticketsInput, setTicketsInput] = useState("1");
  const [bookingError, setBookingError] = useState("");
  const [bookingResult, setBookingResult] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const fetchEventFromUpcoming = useCallback(
    async ({ silent = false } = {}) => {
      if (!silent) {
        setLoadError("");
      }
      try {
        const list = await eventsApi.listUpcoming();
        const matched = Array.isArray(list)
          ? list.find((item) => Number(item.id) === Number(eventId))
          : null;
        if (matched) {
          setEvent(matched);
        } else if (!silent) {
          setEvent(null);
        }
      } catch (err) {
        if (!silent) {
          setLoadError(err?.message || "Unable to load event details.");
        }
      } finally {
        if (!silent) {
          setLoading(false);
        }
      }
    },
    [eventId]
  );

  useEffect(() => {
    if (initialEvent) {
      setEvent(initialEvent);
      setLoading(false);
      return;
    }
    setLoading(true);
    fetchEventFromUpcoming();
  }, [initialEvent, fetchEventFromUpcoming]);

  const parsedTickets = parseTicketQuantity(ticketsInput);
  const eventPassed = event ? isEventInPast(event.event_date) : false;
  const soldOut = event ? event.available_seats <= 0 : false;
  const bookingDisabled =
    !event || eventPassed || soldOut || submitting;

  async function handleBookSubmit(e) {
    e.preventDefault();
    setBookingError("");
    setBookingResult(null);

    if (!event) {
      return;
    }

    if (isEventInPast(event.event_date)) {
      setBookingError("Cannot book tickets for a past or started event.");
      return;
    }

    if (soldOut) {
      setBookingError("This event is sold out.");
      return;
    }

    const quantity = parseTicketQuantity(ticketsInput);
    if (quantity === null) {
      setBookingError("Please enter a valid whole number of tickets (at least 1).");
      return;
    }

    if (quantity > event.available_seats) {
      setBookingError(`Only ${event.available_seats} seat(s) remain available.`);
      return;
    }

    setSubmitting(true);
    try {
      const booking = await bookingsApi.bookEvent(event.id, quantity);
      setBookingResult(booking);
      setTicketsInput("1");
      setEvent((prev) =>
        prev
          ? {
              ...prev,
              available_seats: Math.max(0, prev.available_seats - quantity),
            }
          : prev
      );
      await fetchEventFromUpcoming({ silent: true });
    } catch (err) {
      setBookingError(err?.message || "Unable to complete booking.");
      if (err?.status === 409 || err?.status === 400) {
        await fetchEventFromUpcoming({ silent: true });
      }
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="mx-auto max-w-4xl rounded-2xl border border-border bg-surface p-8">
        <p role="status" className="text-sm text-muted">Loading event details...</p>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="mx-auto max-w-2xl rounded-2xl border border-coral bg-coral/10 p-6 text-center">
        <p className="text-sm font-medium text-coral">{loadError}</p>
        <Link
          to={backPath}
          className="mt-4 inline-block rounded-xl bg-coral px-4 py-2 text-sm font-semibold text-white"
        >
          {backLinkLabel}
        </Link>
      </div>
    );
  }

  if (!event) {
    return (
      <div className="mx-auto max-w-2xl rounded-2xl border border-border bg-surface p-8 text-center">
        <h1 className="text-xl font-bold text-ink">Event unavailable</h1>
        <p className="mt-2 text-sm text-muted">
          This event may have already started or does not exist in upcoming events.
        </p>
        <Link
          to={backPath}
          className="mt-5 inline-block rounded-xl bg-coral px-4 py-2.5 text-sm font-semibold text-white"
        >
          {isAdmin ? backLinkLabel : "Browse Upcoming Events"}
        </Link>
      </div>
    );
  }

  const liveTotal = calculateTotalPrice(event.ticket_price, parsedTickets);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <Link
          to={backPath}
          className="inline-flex items-center text-sm font-medium text-ink/80 hover:text-coral"
        >
          {`← ${backLinkLabel}`}
        </Link>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <section className="overflow-hidden rounded-2xl border border-border bg-surface shadow-xs lg:col-span-2">
          <EventArtworkBanner
            category={event.category}
            eventCode={`Code: ${event.event_code}`}
          />

          <div className="p-6 sm:p-8">
            <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
              {event.name}
            </h1>

            <dl className="mt-6 grid grid-cols-1 gap-4 rounded-2xl border border-border/70 bg-bg p-5 sm:grid-cols-2">
              <div className="rounded-xl bg-surface p-3.5 shadow-2xs">
                <dt className="text-xs font-semibold uppercase tracking-wide text-muted">
                  Venue
                </dt>
                <dd className="mt-1 text-sm font-semibold text-ink">{event.venue}</dd>
              </div>
              <div className="rounded-xl bg-surface p-3.5 shadow-2xs">
                <dt className="text-xs font-semibold uppercase tracking-wide text-muted">
                  Event Date &amp; Time
                </dt>
                <dd className="mt-1 text-sm font-semibold tabular-nums text-ink">
                  {formatEventDate(event.event_date)}
                </dd>
              </div>
              <div className="rounded-xl bg-surface p-3.5 shadow-2xs">
                <dt className="text-xs font-semibold uppercase tracking-wide text-muted">
                  Ticket Price (INR)
                </dt>
                <dd className="mt-1 text-lg font-bold tabular-nums text-ink">
                  {formatPrice(event.ticket_price)}
                </dd>
              </div>
              <div className="rounded-xl bg-surface p-3.5 shadow-2xs">
                <dt className="text-xs font-semibold uppercase tracking-wide text-muted">
                  Seat Availability
                </dt>
                <dd className="mt-1 text-sm font-semibold tabular-nums text-ink">
                  {event.available_seats} of {event.total_seats} seats available
                </dd>
                <div className="mt-2">
                  <SeatAvailabilityBar
                    availableSeats={event.available_seats}
                    totalSeats={event.total_seats}
                  />
                </div>
              </div>
            </dl>

            {eventPassed ? (
              <div className="mt-5 rounded-xl border border-yellow bg-butter/60 px-4 py-3 text-sm font-medium text-ink">
                This event has already started or passed. Ticket booking is closed.
              </div>
            ) : soldOut ? (
              <div className="mt-5 rounded-xl border border-border bg-bg px-4 py-3 text-sm font-medium text-muted">
                All seats for this event are currently booked.
              </div>
            ) : null}
          </div>
        </section>

        <aside className="self-start rounded-2xl border border-border bg-surface p-6 shadow-xs">
          {isAdmin ? (
            <div className="space-y-4">
              <span className="inline-block rounded-full bg-yellow/60 px-3 py-1 text-xs font-semibold text-ink">
                Administrator View
              </span>
              <h2 className="text-lg font-bold text-ink">Event Capacity Summary</h2>
              <p className="text-sm text-muted">
                Ticket booking is restricted to standard user accounts. Manage capacity, pricing, or event details from the Admin Dashboard.
              </p>
              <div className="rounded-xl bg-bg p-4 text-sm space-y-1">
                <p className="font-semibold text-ink">
                  Available Seats: {event.available_seats} / {event.total_seats}
                </p>
                <p className="text-muted">
                  Ticket Price: {formatPrice(event.ticket_price)}
                </p>
              </div>
              <Link
                to="/admin"
                className="inline-flex w-full items-center justify-center rounded-xl bg-coral px-4 py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-90"
              >
                Manage in Admin Dashboard
              </Link>
            </div>
          ) : (
            <>
              <h2 className="text-lg font-bold text-ink">Reserve Tickets</h2>
              <p className="mt-1 text-xs text-muted">
                Select a whole number of tickets to calculate your total.
              </p>

              {bookingResult ? (
                <div
                  role="status"
                  className="mt-4 space-y-2.5 rounded-xl border border-mint bg-mint/25 p-4 text-sm text-ink shadow-2xs"
                >
                  <div className="flex items-center gap-2">
                    <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-mint text-xs font-bold text-ink" aria-hidden="true">
                      ✓
                    </span>
                    <p className="font-bold">Booking Confirmed!</p>
                  </div>
                  <div className="border-t border-mint/60 pt-2">
                    <p className="font-semibold">{event.name}</p>
                    <p className="text-xs text-ink/80">
                      {event.venue} · {formatEventDate(event.event_date)}
                    </p>
                  </div>
                  <div className="space-y-0.5 text-xs tabular-nums">
                    <p>Booking ID: #{bookingResult.id}</p>
                    <p>Tickets: {bookingResult.tickets}</p>
                    <p className="text-sm font-bold text-ink">
                      Total Paid: {formatPrice(bookingResult.total_price)}
                    </p>
                    <p>Status: {bookingResult.status}</p>
                  </div>
                  <Link
                    to="/my-bookings"
                    className="mt-1 inline-block font-semibold text-coral hover:underline"
                  >
                    View My Bookings →
                  </Link>
                </div>
              ) : null}

              <AlertBanner id="booking-error" variant="error" className="mt-4">
                {bookingError}
              </AlertBanner>

              <form onSubmit={handleBookSubmit} className="mt-5 space-y-4" noValidate>
                <div>
                  <label
                    htmlFor="booking-tickets"
                    className="block text-sm font-medium text-ink"
                  >
                    Tickets
                  </label>
                  <div className="mt-1.5 flex items-center gap-2">
                    <button
                      type="button"
                      aria-label="Decrease quantity"
                      disabled={
                        eventPassed ||
                        soldOut ||
                        submitting ||
                        (parsedTickets !== null && parsedTickets <= 1)
                      }
                      onClick={() => {
                        const next = Math.min(
                          event.available_seats,
                          Math.max(1, (parsedTickets ?? 2) - 1)
                        );
                        setTicketsInput(String(next));
                        if (bookingError) setBookingError("");
                      }}
                      className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-border bg-bg text-base font-semibold text-ink transition-colors hover:bg-butter/60 disabled:cursor-not-allowed disabled:opacity-45 cursor-pointer"
                    >
                      −
                    </button>
                    <input
                      id="booking-tickets"
                      type="number"
                      min="1"
                      step="1"
                      max={event.available_seats > 0 ? event.available_seats : undefined}
                      disabled={eventPassed || soldOut || submitting}
                      aria-invalid={bookingError ? "true" : undefined}
                      aria-describedby={bookingError ? "booking-error" : undefined}
                      value={ticketsInput}
                      onChange={(e) => {
                        setTicketsInput(e.target.value);
                        if (bookingError) {
                          setBookingError("");
                        }
                      }}
                      className="h-10 w-full rounded-xl border border-border bg-bg px-3.5 text-center text-sm font-semibold tabular-nums text-ink transition-colors focus:border-coral focus:bg-surface focus:outline-none aria-[invalid=true]:border-coral disabled:bg-disabled/40 disabled:text-muted"
                    />
                    <button
                      type="button"
                      aria-label="Increase quantity"
                      disabled={
                        eventPassed ||
                        soldOut ||
                        submitting ||
                        (parsedTickets !== null && parsedTickets >= event.available_seats)
                      }
                      onClick={() => {
                        const next = Math.min(
                          event.available_seats,
                          Math.max(1, (parsedTickets ?? 0) + 1)
                        );
                        setTicketsInput(String(next));
                        if (bookingError) setBookingError("");
                      }}
                      className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-border bg-bg text-base font-semibold text-ink transition-colors hover:bg-butter/60 disabled:cursor-not-allowed disabled:opacity-45 cursor-pointer"
                    >
                      +
                    </button>
                  </div>
                </div>

                <div className="flex items-center justify-between rounded-xl border border-butter bg-butter/55 px-4 py-3">
                  <span className="text-sm font-medium text-ink">Estimated Total</span>
                  <span className="text-lg font-bold tabular-nums text-ink">{liveTotal}</span>
                </div>

                {!isAuthenticated && !eventPassed && !soldOut ? (
                  <div className="space-y-3">
                    <Link
                      to="/login"
                      state={{ from: location }}
                      className="inline-flex w-full items-center justify-center rounded-xl bg-coral px-4 py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-90"
                    >
                      Sign In to Book
                    </Link>
                    <p className="text-center text-xs text-muted">
                      You need an account to reserve seats.
                    </p>
                  </div>
                ) : (
                  <button
                    type="submit"
                    disabled={bookingDisabled}
                    className="w-full rounded-xl bg-coral px-4 py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:bg-disabled disabled:text-muted cursor-pointer"
                  >
                    {eventPassed
                      ? "Event Passed"
                      : soldOut
                      ? "Sold Out"
                      : submitting
                      ? "Booking..."
                      : "Book Tickets"}
                  </button>
                )}
              </form>
            </>
          )}
        </aside>
      </div>
    </div>
  );
}
