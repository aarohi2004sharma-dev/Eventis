import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import AlertBanner from "../components/AlertBanner.jsx";
import { SeatAvailabilityBar } from "../components/EventVisuals.jsx";
import { eventsApi } from "../api/client.js";
import {
  formatEventDate,
  formatPrice,
  parseTicketQuantity,
} from "../utils/formatters.js";

const EMPTY_FORM = {
  event_code: "",
  name: "",
  venue: "",
  category: "",
  event_date: "",
  ticket_price: "",
  total_seats: "",
  available_seats: "",
};

const LABEL_CLASS =
  "block text-xs font-semibold uppercase tracking-wide text-muted";
const INPUT_CLASS =
  "mt-1 w-full rounded-xl border border-border bg-bg px-3 py-2 text-sm text-ink transition-colors placeholder:text-muted focus:border-coral focus:bg-surface focus:outline-none aria-[invalid=true]:border-coral";

function toDateTimeLocalValue(isoValue) {
  if (!isoValue) {
    return "";
  }
  const date = new Date(isoValue);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  const pad = (num) => String(num).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(
    date.getDate()
  )}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function parseNonNegativeInt(rawValue) {
  const trimmed = String(rawValue ?? "").trim();
  if (!/^(0|[1-9]\d*)$/.test(trimmed)) {
    return null;
  }
  const num = Number(trimmed);
  return Number.isSafeInteger(num) ? num : null;
}

function isValidPrice(rawValue) {
  return /^\d+(?:\.\d{1,2})?$/.test(String(rawValue ?? "").trim());
}

function sortEventsByDate(list) {
  return [...list].sort(
    (a, b) => new Date(a.event_date).getTime() - new Date(b.event_date).getTime()
  );
}

function validateEventForm(form, { isEditing = false, bookedSeats = 0 } = {}) {
  const eventCode = form.event_code.trim();
  const name = form.name.trim();
  const venue = form.venue.trim();
  const category = form.category.trim();
  const ticketPrice = String(form.ticket_price).trim();

  if (!eventCode || !name || !venue || !category || !form.event_date) {
    return {
      error: "Please fill in all required event details.",
      fields: {
        event_code: !eventCode,
        name: !name,
        venue: !venue,
        category: !category,
        event_date: !form.event_date,
      },
    };
  }

  const parsedDate = new Date(form.event_date);
  if (Number.isNaN(parsedDate.getTime())) {
    return {
      error: "Please enter a valid event date and time.",
      fields: { event_date: true },
    };
  }

  if (!isValidPrice(ticketPrice)) {
    return {
      error: "Please enter a valid non-negative ticket price in INR (e.g. 499 or 499.99).",
      fields: { ticket_price: true },
    };
  }

  const totalSeats = parseNonNegativeInt(form.total_seats);
  const rawAvailable = String(form.available_seats ?? "").trim();
  const availableSeats =
    !isEditing && rawAvailable === "" && totalSeats !== null
      ? totalSeats
      : parseNonNegativeInt(form.available_seats);
  if (totalSeats === null || availableSeats === null) {
    return {
      error: "Total seats and available seats must be non-negative whole numbers.",
      fields: {
        total_seats: totalSeats === null,
        available_seats: availableSeats === null,
      },
    };
  }

  if (availableSeats > totalSeats) {
    return {
      error: "Available seats cannot exceed total seats.",
      fields: { available_seats: true },
    };
  }

  if (isEditing && availableSeats + bookedSeats > totalSeats) {
    return {
      error: `Available seats plus booked seats (${bookedSeats}) cannot exceed total seats.`,
      fields: { total_seats: true, available_seats: true },
    };
  }

  return {
    payload: {
      event_code: eventCode,
      name,
      venue,
      category,
      event_date: parsedDate.toISOString(),
      ticket_price: ticketPrice,
      total_seats: totalSeats,
      available_seats: availableSeats,
    },
  };
}

export default function AdminDashboardPage() {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  const [form, setForm] = useState(EMPTY_FORM);
  const [editingEventId, setEditingEventId] = useState(null);
  const [formError, setFormError] = useState("");
  const [formFieldErrors, setFormFieldErrors] = useState({});
  const [saving, setSaving] = useState(false);

  const [confirmDeleteId, setConfirmDeleteId] = useState(null);
  const [deletingId, setDeletingId] = useState(null);

  const [seatInputs, setSeatInputs] = useState({});
  const [seatErrorId, setSeatErrorId] = useState(null);
  const [addingSeatsId, setAddingSeatsId] = useState(null);
  const confirmDeleteButtonRef = useRef(null);
  const deleteTriggerRefs = useRef(new Map());
  const restoreDeleteFocusIdRef = useRef(null);
  const formSectionRef = useRef(null);

  useEffect(() => {
    if (confirmDeleteId !== null) {
      confirmDeleteButtonRef.current?.focus();
    } else if (restoreDeleteFocusIdRef.current !== null) {
      const targetId = restoreDeleteFocusIdRef.current;
      restoreDeleteFocusIdRef.current = null;
      deleteTriggerRefs.current.get(targetId)?.focus();
    }
  }, [confirmDeleteId]);

  const loadEvents = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await eventsApi.listUpcoming();
      setEvents(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(err?.message || "Failed to load upcoming events.");
    } finally {
      setLoading(false);
    }
  }, []);

  const syncEventsSilently = useCallback(async () => {
    try {
      const data = await eventsApi.listUpcoming();
      if (Array.isArray(data)) {
        setEvents(sortEventsByDate(data));
      }
    } catch {
      // Preserve existing visible error banner if silent refresh fails
    }
  }, []);

  const editingEvent =
    editingEventId !== null
      ? events.find((item) => item.id === editingEventId) ?? null
      : null;
  const editingBookedSeats = editingEvent
    ? Math.max(0, editingEvent.total_seats - editingEvent.available_seats)
    : 0;

  useEffect(() => {
    loadEvents();
  }, [loadEvents]);

  function handleFieldChange(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
    if (formFieldErrors[field]) {
      setFormFieldErrors((prev) => ({ ...prev, [field]: false }));
    }
  }

  function handleStartEdit(eventItem) {
    setFormError("");
    setFormFieldErrors({});
    setSuccessMessage("");
    setConfirmDeleteId(null);
    setEditingEventId(eventItem.id);
    setForm({
      event_code: eventItem.event_code ?? "",
      name: eventItem.name ?? "",
      venue: eventItem.venue ?? "",
      category: eventItem.category ?? "",
      event_date: toDateTimeLocalValue(eventItem.event_date),
      ticket_price: String(eventItem.ticket_price ?? ""),
      total_seats: String(eventItem.total_seats ?? ""),
      available_seats: String(eventItem.available_seats ?? ""),
    });
    formSectionRef.current?.scrollIntoView?.({ behavior: "smooth", block: "nearest" });
  }

  function handleCancelEdit() {
    setEditingEventId(null);
    setForm(EMPTY_FORM);
    setFormError("");
    setFormFieldErrors({});
  }

  async function handleFormSubmit(e) {
    e.preventDefault();
    setFormError("");
    setFormFieldErrors({});
    setSuccessMessage("");
    setError("");

    const { error: validationError, fields, payload } = validateEventForm(form, {
      isEditing: editingEventId !== null,
      bookedSeats: editingBookedSeats,
    });
    if (validationError) {
      setFormError(validationError);
      setFormFieldErrors(fields ?? {});
      return;
    }

    setSaving(true);
    try {
      if (editingEventId !== null) {
        const updated = await eventsApi.update(editingEventId, payload);
        setEvents((prev) =>
          sortEventsByDate(
            prev.map((item) => (item.id === editingEventId ? updated : item))
          )
        );
        setSuccessMessage(`Updated event "${updated.name}".`);
        setEditingEventId(null);
        setForm(EMPTY_FORM);
      } else {
        const created = await eventsApi.create(payload);
        setEvents((prev) => sortEventsByDate([...prev, created]));
        setSuccessMessage(`Created event "${created.name}".`);
        setForm(EMPTY_FORM);
      }
    } catch (err) {
      if (err?.status === 409) {
        setFormFieldErrors({ event_code: true });
      }
      if (err?.status === 404 || err?.status === 422) {
        await syncEventsSilently();
      }
      setFormError(err?.message || "Unable to save event.");
    } finally {
      setSaving(false);
    }
  }

  async function handleConfirmDelete(eventId) {
    setError("");
    setSuccessMessage("");
    setDeletingId(eventId);
    try {
      await eventsApi.remove(eventId);
      setEvents((prev) => prev.filter((item) => item.id !== eventId));
      setConfirmDeleteId(null);
      if (editingEventId === eventId) {
        handleCancelEdit();
      }
      setSuccessMessage("Event deleted successfully.");
      await syncEventsSilently();
    } catch (err) {
      setConfirmDeleteId(null);
      setError(err?.message || "Unable to delete event.");
      if (err?.status === 404 || err?.status === 409) {
        await syncEventsSilently();
      }
    } finally {
      setDeletingId(null);
    }
  }

  function handleCancelDelete(eventId) {
    restoreDeleteFocusIdRef.current = eventId;
    setConfirmDeleteId(null);
  }

  async function handleAddSeats(e, eventItem) {
    e.preventDefault();
    setError("");
    setSeatErrorId(null);
    setSuccessMessage("");
    const seats = parseTicketQuantity(seatInputs[eventItem.id]);
    if (seats === null) {
      setSeatErrorId(eventItem.id);
      setError("Please enter a positive whole number of seats (at least 1).");
      return;
    }

    setAddingSeatsId(eventItem.id);
    try {
      const updated = await eventsApi.addSeats(eventItem.id, seats);
      setEvents((prev) =>
        prev.map((item) => (item.id === eventItem.id ? updated : item))
      );
      setSeatInputs((prev) => ({ ...prev, [eventItem.id]: "" }));
      setSuccessMessage(
        `Added ${seats} seat${seats === 1 ? "" : "s"} to "${updated.name}".`
      );
    } catch (err) {
      setSeatErrorId(eventItem.id);
      setError(err?.message || "Unable to add seats.");
      if (err?.status === 404) {
        await syncEventsSilently();
      }
    } finally {
      setAddingSeatsId(null);
    }
  }

  return (
    <div className="space-y-8">
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-butter bg-butter/55 px-6 py-6 shadow-xs">
        <div>
          <span className="inline-block rounded-full bg-yellow/75 px-3 py-1 text-xs font-semibold text-ink">
            Administrator Tools
          </span>
          <h1 className="mt-2 text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Admin Dashboard
          </h1>
          <p className="mt-1 text-sm text-ink/80">
            Create upcoming events, update schedules or pricing, manage seat capacity, and remove unused events.
          </p>
        </div>

        <button
          type="button"
          onClick={loadEvents}
          disabled={loading}
          className="rounded-xl border border-border bg-surface px-4 py-2 text-sm font-semibold text-ink shadow-2xs transition-colors hover:bg-butter/60 disabled:cursor-not-allowed cursor-pointer"
        >
          Refresh Events
        </button>
      </section>

      <AlertBanner variant="success">{successMessage}</AlertBanner>
      <AlertBanner id="admin-dashboard-error" variant="error">
        {error}
      </AlertBanner>

      <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
        <section
          ref={formSectionRef}
          aria-label={editingEventId !== null ? "Edit event" : "Create event"}
          className={`self-start rounded-2xl border bg-surface p-6 shadow-xs lg:col-span-5 lg:sticky lg:top-32 ${
            editingEventId !== null ? "border-yellow ring-2 ring-butter/80" : "border-border"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-lg font-bold text-ink">
                {editingEventId !== null ? "Edit Event" : "Create New Event"}
              </h2>
              {editingEvent ? (
                <p className="mt-0.5 text-xs font-medium text-muted">
                  Editing: {editingEvent.name}
                </p>
              ) : null}
            </div>
            {editingEventId !== null ? (
              <button
                type="button"
                onClick={handleCancelEdit}
                className="rounded-lg border border-yellow bg-butter/50 px-2.5 py-1 text-xs font-semibold text-ink transition-colors hover:bg-butter cursor-pointer"
              >
                Cancel Edit
              </button>
            ) : null}
          </div>

          <AlertBanner id="admin-form-error" variant="error" className="mt-4">
            {formError}
          </AlertBanner>

          <form onSubmit={handleFormSubmit} className="mt-4 space-y-3.5" noValidate>
            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
              <div>
                <label htmlFor="admin-event-code" className={LABEL_CLASS}>
                  Event Code
                </label>
                <input
                  id="admin-event-code"
                  type="text"
                  required
                  maxLength={50}
                  aria-invalid={formFieldErrors.event_code ? "true" : undefined}
                  aria-describedby={formError ? "admin-form-error" : undefined}
                  value={form.event_code}
                  onChange={(e) => handleFieldChange("event_code", e.target.value)}
                  placeholder="EVT-101"
                  className={INPUT_CLASS}
                />
              </div>

              <div>
                <label htmlFor="admin-event-category" className={LABEL_CLASS}>
                  Category
                </label>
                <input
                  id="admin-event-category"
                  type="text"
                  required
                  maxLength={100}
                  aria-invalid={formFieldErrors.category ? "true" : undefined}
                  aria-describedby={formError ? "admin-form-error" : undefined}
                  value={form.category}
                  onChange={(e) => handleFieldChange("category", e.target.value)}
                  placeholder="Music"
                  className={INPUT_CLASS}
                />
              </div>
            </div>

            <div>
              <label htmlFor="admin-event-name" className={LABEL_CLASS}>
                Event Name
              </label>
              <input
                id="admin-event-name"
                type="text"
                required
                maxLength={200}
                aria-invalid={formFieldErrors.name ? "true" : undefined}
                aria-describedby={formError ? "admin-form-error" : undefined}
                value={form.name}
                onChange={(e) => handleFieldChange("name", e.target.value)}
                placeholder="Sunset Jazz Festival"
                className={INPUT_CLASS}
              />
            </div>

            <div>
              <label htmlFor="admin-event-venue" className={LABEL_CLASS}>
                Venue
              </label>
              <input
                id="admin-event-venue"
                type="text"
                required
                maxLength={200}
                aria-invalid={formFieldErrors.venue ? "true" : undefined}
                aria-describedby={formError ? "admin-form-error" : undefined}
                value={form.venue}
                onChange={(e) => handleFieldChange("venue", e.target.value)}
                placeholder="Blue Note Arena"
                className={INPUT_CLASS}
              />
            </div>

            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
              <div>
                <label htmlFor="admin-event-date" className={LABEL_CLASS}>
                  Event Date
                </label>
                <input
                  id="admin-event-date"
                  type="datetime-local"
                  required
                  aria-invalid={formFieldErrors.event_date ? "true" : undefined}
                  aria-describedby={formError ? "admin-form-error" : undefined}
                  value={form.event_date}
                  onChange={(e) => handleFieldChange("event_date", e.target.value)}
                  className={INPUT_CLASS}
                />
              </div>

              <div>
                <label htmlFor="admin-ticket-price" className={LABEL_CLASS}>
                  Ticket Price (₹)
                </label>
                <input
                  id="admin-ticket-price"
                  type="number"
                  min="0"
                  step="0.01"
                  required
                  aria-invalid={formFieldErrors.ticket_price ? "true" : undefined}
                  aria-describedby={formError ? "admin-form-error" : undefined}
                  value={form.ticket_price}
                  onChange={(e) => handleFieldChange("ticket_price", e.target.value)}
                  placeholder="499"
                  className={INPUT_CLASS}
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
              <div>
                <label htmlFor="admin-total-seats" className={LABEL_CLASS}>
                  Total Seats
                </label>
                <input
                  id="admin-total-seats"
                  type="number"
                  min="0"
                  step="1"
                  required
                  aria-invalid={formFieldErrors.total_seats ? "true" : undefined}
                  aria-describedby={formError ? "admin-form-error" : undefined}
                  value={form.total_seats}
                  onChange={(e) => handleFieldChange("total_seats", e.target.value)}
                  placeholder="100"
                  className={INPUT_CLASS}
                />
              </div>

              <div>
                <label htmlFor="admin-available-seats" className={LABEL_CLASS}>
                  Available Seats
                </label>
                <input
                  id="admin-available-seats"
                  type="number"
                  min="0"
                  step="1"
                  required
                  aria-invalid={formFieldErrors.available_seats ? "true" : undefined}
                  aria-describedby={formError ? "admin-form-error" : undefined}
                  value={form.available_seats}
                  onChange={(e) => handleFieldChange("available_seats", e.target.value)}
                  placeholder={editingEventId !== null ? "100" : "Defaults to total"}
                  className={INPUT_CLASS}
                />
              </div>
            </div>

            {editingEvent ? (
              <p className="text-xs text-muted">
                Booked seats: {editingBookedSeats} (available seats + booked seats cannot exceed total seats)
              </p>
            ) : null}

            <button
              type="submit"
              disabled={saving}
              className="w-full rounded-xl bg-coral px-4 py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:bg-disabled disabled:text-muted cursor-pointer"
            >
              {saving
                ? "Saving..."
                : editingEventId !== null
                ? "Save Changes"
                : "Create Event"}
            </button>
          </form>
        </section>

        <section aria-label="Manage upcoming events" className="space-y-4 lg:col-span-7">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-ink">Manage Upcoming Events</h2>
            {!loading ? (
              <span className="text-sm text-muted">
                {events.length} {events.length === 1 ? "event" : "events"}
              </span>
            ) : null}
          </div>

          {loading ? (
            <div className="space-y-4" aria-busy="true">
              <p role="status" className="sr-only">
                Loading upcoming events...
              </p>
              {[1, 2].map((item) => (
                <div
                  key={item}
                  className="h-36 animate-pulse rounded-2xl border border-border bg-surface p-6"
                />
              ))}
            </div>
          ) : events.length === 0 ? (
            <div className="rounded-2xl border border-border bg-surface px-6 py-12 text-center">
              <p className="text-base font-semibold text-ink">
                No upcoming events found.
              </p>
              <p className="mt-1 text-sm text-muted">
                Use the form to create your first upcoming event.
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {events.map((eventItem) => {
                const isConfirmingDelete = confirmDeleteId === eventItem.id;
                const isDeleting = deletingId === eventItem.id;
                const isAddingSeats = addingSeatsId === eventItem.id;

                return (
                  <article
                    key={eventItem.id}
                    className="rounded-2xl border border-border bg-surface p-5 shadow-xs transition-all duration-200 hover:border-yellow hover:shadow-sm sm:p-6"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded-full bg-butter px-2.5 py-0.5 text-xs font-semibold text-ink">
                            {eventItem.category}
                          </span>
                          <span className="font-mono text-xs font-medium text-muted">
                            {eventItem.event_code}
                          </span>
                        </div>
                        <h3
                          id={`admin-event-title-${eventItem.id}`}
                          className="mt-2 text-lg font-bold text-ink"
                        >
                          {eventItem.name}
                        </h3>
                        <p className="mt-1 text-sm text-muted">
                          {eventItem.venue} · {formatEventDate(eventItem.event_date)}
                        </p>
                      </div>

                      <div className="w-full space-y-1.5 text-left sm:w-auto sm:min-w-[140px] sm:text-right">
                        <p className="text-lg font-bold tabular-nums text-ink">
                          {formatPrice(eventItem.ticket_price)}
                        </p>
                        <span className="inline-block rounded-full bg-mint/45 px-3 py-1 text-xs font-semibold tabular-nums text-ink">
                          {eventItem.available_seats} / {eventItem.total_seats} seats
                        </span>
                        <SeatAvailabilityBar
                          availableSeats={eventItem.available_seats}
                          totalSeats={eventItem.total_seats}
                        />
                      </div>
                    </div>

                    <div className="mt-4 flex flex-col gap-3 border-t border-border pt-4 sm:flex-row sm:items-end sm:justify-between">
                      <form
                        onSubmit={(e) => handleAddSeats(e, eventItem)}
                        className="flex flex-wrap items-end gap-2"
                        noValidate
                      >
                        <div>
                          <label
                            htmlFor={`add-seats-${eventItem.id}`}
                            className="block text-xs font-medium text-muted"
                          >
                            Seats to add
                          </label>
                          <input
                            id={`add-seats-${eventItem.id}`}
                            type="number"
                            min="1"
                            step="1"
                            aria-invalid={seatErrorId === eventItem.id ? "true" : undefined}
                            aria-describedby={
                              seatErrorId === eventItem.id && error
                                ? "admin-dashboard-error"
                                : `admin-event-title-${eventItem.id}`
                            }
                            value={seatInputs[eventItem.id] ?? ""}
                            onChange={(e) => {
                              setSeatInputs((prev) => ({
                                ...prev,
                                [eventItem.id]: e.target.value,
                              }));
                              if (seatErrorId === eventItem.id) {
                                setSeatErrorId(null);
                              }
                            }}
                            placeholder="10"
                            className="mt-1 w-24 rounded-xl border border-border bg-bg px-3 py-1.5 text-sm tabular-nums text-ink transition-colors focus:border-coral focus:bg-surface focus:outline-none aria-[invalid=true]:border-coral"
                          />
                        </div>
                        <button
                          type="submit"
                          disabled={isAddingSeats}
                          aria-describedby={`admin-event-title-${eventItem.id}`}
                          className="rounded-xl bg-mint px-3.5 py-2 text-xs font-semibold text-ink shadow-2xs transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:bg-disabled cursor-pointer"
                        >
                          {isAddingSeats ? "Adding..." : "Add Seats"}
                        </button>
                      </form>

                      <div className="flex flex-wrap items-center gap-2">
                        <Link
                          to={`/events/${eventItem.id}`}
                          state={{ event: eventItem }}
                          aria-describedby={`admin-event-title-${eventItem.id}`}
                          className="rounded-xl border border-border bg-surface px-3.5 py-2 text-xs font-semibold text-ink transition-colors hover:bg-butter/50"
                        >
                          View Details
                        </Link>

                        <button
                          type="button"
                          onClick={() => handleStartEdit(eventItem)}
                          aria-describedby={`admin-event-title-${eventItem.id}`}
                          className="rounded-xl border border-border bg-bg px-3.5 py-2 text-xs font-semibold text-ink transition-colors hover:bg-butter/50 cursor-pointer"
                        >
                          Edit
                        </button>

                        {isConfirmingDelete ? (
                          <div
                            className="flex flex-wrap items-center gap-2 rounded-xl border border-coral/35 bg-coral/5 px-2.5 py-1.5"
                            role="group"
                            aria-label={`Confirm deleting ${eventItem.name}`}
                            onKeyDown={(e) => {
                              if (e.key === "Escape" && !isDeleting) {
                                handleCancelDelete(eventItem.id);
                              }
                            }}
                          >
                            <button
                              ref={confirmDeleteButtonRef}
                              type="button"
                              disabled={isDeleting}
                              onClick={() => handleConfirmDelete(eventItem.id)}
                              aria-describedby={`admin-event-title-${eventItem.id}`}
                              className="rounded-lg bg-coral px-3 py-1.5 text-xs font-semibold text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed cursor-pointer"
                            >
                              {isDeleting ? "Deleting..." : "Confirm Delete"}
                            </button>
                            <button
                              type="button"
                              disabled={isDeleting}
                              onClick={() => handleCancelDelete(eventItem.id)}
                              aria-describedby={`admin-event-title-${eventItem.id}`}
                              className="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-ink cursor-pointer"
                            >
                              Cancel
                            </button>
                          </div>
                        ) : (
                          <button
                            ref={(el) => {
                              if (el) {
                                deleteTriggerRefs.current.set(eventItem.id, el);
                              } else {
                                deleteTriggerRefs.current.delete(eventItem.id);
                              }
                            }}
                            type="button"
                            onClick={() => setConfirmDeleteId(eventItem.id)}
                            aria-describedby={`admin-event-title-${eventItem.id}`}
                            className="rounded-xl border border-coral bg-surface px-3.5 py-2 text-xs font-semibold text-coral transition-colors hover:bg-coral hover:text-white cursor-pointer"
                          >
                            Delete
                          </button>
                        )}
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
