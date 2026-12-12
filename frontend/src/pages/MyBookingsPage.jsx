import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import AlertBanner from "../components/AlertBanner.jsx";
import { bookingsApi, eventsApi } from "../api/client.js";
import {
  formatEventDate,
  formatPrice,
  isEventInPast,
} from "../utils/formatters.js";

export default function MyBookingsPage() {
  const [bookings, setBookings] = useState([]);
  const [upcomingEvents, setUpcomingEvents] = useState([]);
  const [eventsLoaded, setEventsLoaded] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionMessage, setActionMessage] = useState("");
  const [cancellingId, setCancellingId] = useState(null);

  const syncBookingsAndEvents = useCallback(async ({ silent = false } = {}) => {
    const [bookingsResult, eventsResult] = await Promise.allSettled([
      bookingsApi.getMyBookings(),
      eventsApi.listUpcoming(),
    ]);

    if (bookingsResult.status === "fulfilled") {
      setBookings(Array.isArray(bookingsResult.value) ? bookingsResult.value : []);
    } else if (!silent) {
      setError(bookingsResult.reason?.message || "Unable to load your bookings.");
    }

    if (eventsResult.status === "fulfilled") {
      setUpcomingEvents(Array.isArray(eventsResult.value) ? eventsResult.value : []);
      setEventsLoaded(true);
    } else if (!silent) {
      setEventsLoaded(false);
    }
  }, []);

  const loadBookings = useCallback(async () => {
    setLoading(true);
    setError("");
    await syncBookingsAndEvents({ silent: false });
    setLoading(false);
  }, [syncBookingsAndEvents]);

  useEffect(() => {
    loadBookings();
  }, [loadBookings]);

  const eventsById = useMemo(() => {
    const map = new Map();
    for (const item of upcomingEvents) {
      map.set(item.id, item);
    }
    return map;
  }, [upcomingEvents]);

  async function handleCancelBooking(bookingId) {
    setError("");
    setActionMessage("");
    setCancellingId(bookingId);
    try {
      const updated = await bookingsApi.cancelBooking(bookingId);
      setBookings((prev) =>
        prev.map((item) => (item.id === bookingId ? updated : item))
      );
      setActionMessage(`Booking #${bookingId} has been cancelled and seats restored.`);
    } catch (err) {
      setError(err?.message || "Unable to cancel booking.");
      if (err?.status === 400 || err?.status === 409) {
        await syncBookingsAndEvents({ silent: true });
      }
    } finally {
      setCancellingId(null);
    }
  }

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-butter bg-butter/50 px-6 py-6 shadow-xs">
        <div>
          <span className="inline-block rounded-full bg-yellow/65 px-3 py-0.5 text-xs font-semibold text-ink">
            Reservations
          </span>
          <h1 className="mt-2 text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            My Bookings
          </h1>
          <p className="mt-1 text-sm text-ink/80">
            Review your ticket reservations and cancel upcoming confirmed bookings before the event starts.
          </p>
        </div>
        <Link
          to="/dashboard"
          className="rounded-xl bg-coral px-4 py-2.5 text-sm font-semibold text-white shadow-2xs transition-opacity hover:opacity-90"
        >
          Browse Events
        </Link>
      </section>

      <AlertBanner variant="success">{actionMessage}</AlertBanner>

      <AlertBanner
        variant="error"
        action={
          error ? (
            <button
              type="button"
              onClick={loadBookings}
              className="rounded-lg bg-coral px-3 py-1.5 text-xs font-semibold text-white cursor-pointer"
            >
              Retry
            </button>
          ) : null
        }
      >
        {error}
      </AlertBanner>

      {loading ? (
        <div className="space-y-4" aria-busy="true">
          <p role="status" className="sr-only">
            Loading your bookings...
          </p>
          {[1, 2].map((item) => (
            <div
              key={item}
              className="h-32 animate-pulse rounded-2xl border border-border bg-surface p-6"
            />
          ))}
        </div>
      ) : bookings.length === 0 ? (
        <div className="rounded-2xl border border-border bg-surface px-6 py-12 text-center shadow-xs">
          <div
            aria-hidden="true"
            className="mx-auto mb-3 inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-butter/80 text-coral"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-6 w-6">
              <path d="M4 7a2 2 0 012-2h12a2 2 0 012 2v3a2 2 0 100 4v3a2 2 0 01-2 2H6a2 2 0 01-2-2v-3a2 2 0 100-4V7z" />
            </svg>
          </div>
          <p className="text-base font-semibold text-ink">
            You do not have any bookings yet.
          </p>
          <p className="mt-1 text-sm text-muted">
            Explore upcoming events and reserve your first seat.
          </p>
          <Link
            to="/dashboard"
            className="mt-4 inline-block rounded-xl bg-coral px-4 py-2.5 text-sm font-semibold text-white shadow-2xs transition-opacity hover:opacity-90"
          >
            Explore Events
          </Link>
        </div>
      ) : (
        <div className="space-y-4">
          {bookings.map((booking) => {
            const linkedEvent = eventsById.get(booking.event_id) ?? null;
            const isConfirmed = booking.status === "Confirmed";
            const isPastBooking = eventsLoaded
              ? !linkedEvent || isEventInPast(linkedEvent.event_date)
              : false;
            const canCancel = isConfirmed && !isPastBooking;
            const isCancelling = cancellingId === booking.id;

            return (
              <article
                key={booking.id}
                className={`flex flex-col justify-between gap-4 rounded-2xl border border-border border-l-4 bg-surface p-6 shadow-xs transition-shadow hover:shadow-sm sm:flex-row sm:items-center ${
                  isConfirmed ? "border-l-mint" : "border-l-coral/60"
                }`}
              >
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span
                      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
                        isConfirmed
                          ? "bg-mint/45 text-ink"
                          : "bg-coral/15 text-coral"
                      }`}
                    >
                      <span
                        aria-hidden="true"
                        className={`h-1.5 w-1.5 rounded-full ${
                          isConfirmed ? "bg-ink" : "bg-coral"
                        }`}
                      />
                      {booking.status}
                    </span>
                    <span className="font-mono text-xs font-medium text-muted">
                      Booking #{booking.id}
                    </span>
                    {isPastBooking ? (
                      <span className="rounded-full bg-butter px-2.5 py-0.5 text-xs font-medium text-ink">
                        Past Event
                      </span>
                    ) : null}
                  </div>

                  <h2 className="text-lg font-bold text-ink">
                    {linkedEvent ? (
                      <Link
                        to={`/events/${linkedEvent.id}`}
                        state={{ event: linkedEvent }}
                        className="hover:text-coral hover:underline"
                      >
                        {linkedEvent.name}
                      </Link>
                    ) : (
                      `Past or Archived Event (#${booking.event_id})`
                    )}
                  </h2>

                  <div className="flex flex-wrap gap-x-6 gap-y-1 text-sm text-muted">
                    {linkedEvent ? (
                      <>
                        <span>Venue: {linkedEvent.venue}</span>
                        <span>Event Date: {formatEventDate(linkedEvent.event_date)}</span>
                      </>
                    ) : (
                      <span>Event has started or is no longer in upcoming listings</span>
                    )}
                    <span>Booked: {formatEventDate(booking.booking_date)}</span>
                  </div>
                </div>

                <div className="flex flex-col items-start gap-3 border-t border-border pt-4 sm:items-end sm:border-t-0 sm:pt-0">
                  <div className="sm:text-right">
                    <p className="text-xs uppercase tracking-wide text-muted">
                      {booking.tickets} {booking.tickets === 1 ? "ticket" : "tickets"}
                    </p>
                    <p className="text-xl font-bold tabular-nums text-ink">
                      {formatPrice(booking.total_price)}
                    </p>
                  </div>

                  {isConfirmed ? (
                    <div className="flex flex-col items-start gap-1 sm:items-end">
                      <button
                        type="button"
                        disabled={!canCancel || isCancelling}
                        onClick={() => handleCancelBooking(booking.id)}
                        className="rounded-xl border border-coral bg-surface px-4 py-2 text-sm font-semibold text-coral transition-colors hover:bg-coral hover:text-white disabled:cursor-not-allowed disabled:border-border disabled:bg-disabled/40 disabled:text-muted cursor-pointer"
                      >
                        {isCancelling ? "Cancelling..." : "Cancel Booking"}
                      </button>
                      {isPastBooking ? (
                        <span className="text-xs text-muted">
                          Cancellation closed for past events
                        </span>
                      ) : null}
                    </div>
                  ) : null}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
