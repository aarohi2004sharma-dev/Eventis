import { Link } from "react-router-dom";

export default function WelcomePage() {
  return (
    <div className="mx-auto max-w-5xl space-y-10 py-4">
      <section className="rounded-3xl border border-butter bg-butter/55 px-6 py-10 shadow-xs sm:px-10 sm:py-12">
        <div className="max-w-2xl space-y-4">
          <span className="inline-flex items-center rounded-full bg-yellow/75 px-3.5 py-1 text-xs font-semibold text-ink">
            Event Ticket Booking System
          </span>
          <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-4xl">
            Welcome to Eventis
          </h1>
          <p className="text-sm leading-relaxed text-ink/80 sm:text-base">
            Sign in to access your personalized Eventis dashboard. Standard users can discover upcoming events, filter by venue, date, category, or price, reserve seats, and manage bookings. Administrators manage events and seat capacity from the Admin Dashboard.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <Link
              to="/login"
              className="rounded-xl bg-coral px-5 py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-90"
            >
              Sign In
            </Link>
            <Link
              to="/register"
              className="rounded-xl border border-border bg-surface px-5 py-2.5 text-sm font-semibold text-ink transition-colors hover:bg-butter/60"
            >
              Create Account
            </Link>
          </div>
        </div>
      </section>

      <section aria-label="Platform capabilities" className="grid grid-cols-1 gap-6 md:grid-cols-3">
        <div className="rounded-2xl border border-border bg-surface p-6 shadow-xs">
          <span className="inline-block rounded-full bg-mint/45 px-3 py-1 text-xs font-semibold text-ink">
            For Attendees
          </span>
          <h2 className="mt-3 text-lg font-bold text-ink">Discover &amp; Book</h2>
          <p className="mt-2 text-sm text-muted">
            Search upcoming concerts, conferences, and workshops with live seat counts and transparent total pricing.
          </p>
        </div>

        <div className="rounded-2xl border border-border bg-surface p-6 shadow-xs">
          <span className="inline-block rounded-full bg-butter px-3 py-1 text-xs font-semibold text-ink">
            My Bookings
          </span>
          <h2 className="mt-3 text-lg font-bold text-ink">Manage Reservations</h2>
          <p className="mt-2 text-sm text-muted">
            Track confirmed bookings and cancel eligible reservations before an event starts to restore seat availability.
          </p>
        </div>

        <div className="rounded-2xl border border-border bg-surface p-6 shadow-xs">
          <span className="inline-block rounded-full bg-yellow/55 px-3 py-1 text-xs font-semibold text-ink">
            For Organizers
          </span>
          <h2 className="mt-3 text-lg font-bold text-ink">Role-Based Admin Tools</h2>
          <p className="mt-2 text-sm text-muted">
            Administrators are routed directly to the Admin Dashboard to create, update, delete events, and expand seating.
          </p>
        </div>
      </section>
    </div>
  );
}
