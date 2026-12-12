import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import App from "../../App.jsx";
import { AuthProvider } from "../../context/AuthContext.jsx";
import EventsPage from "../EventsPage.jsx";
import EventDetailsPage from "../EventDetailsPage.jsx";
import MyBookingsPage from "../MyBookingsPage.jsx";
import { ApiError, bookingsApi, eventsApi } from "../../api/client.js";
import { TOKEN_STORAGE_KEY } from "../../utils/jwt.js";

function makeJwt(payload) {
  const encode = (obj) =>
    btoa(JSON.stringify(obj))
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
  return `${encode({ alg: "HS256", typ: "JWT" })}.${encode(payload)}.sig`;
}

function makeUserToken() {
  const futureExp = Math.floor(Date.now() / 1000) + 3600;
  return makeJwt({ sub: "maya@example.com", role: "User", exp: futureExp });
}

const upcomingEvent = {
  id: 10,
  event_code: "EVT-210",
  name: "Indie Acoustic Night",
  venue: "Lantern Theater",
  category: "Music",
  event_date: "2099-08-18T20:00:00Z",
  ticket_price: "49.99",
  total_seats: 80,
  available_seats: 5,
  created_at: "2026-01-01T00:00:00Z",
};

describe("Step 2: Complete User Booking Journey", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("validates invalid date/price filter ranges and surfaces backend search errors on EventsPage", async () => {
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce([upcomingEvent]);
    const searchSpy = vi
      .spyOn(eventsApi, "search")
      .mockRejectedValueOnce(new ApiError("Invalid filter parameters", 422));

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <AuthProvider>
          <EventsPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Indie Acoustic Night")).toBeInTheDocument();

    // Invalid price range (min > max)
    await user.type(screen.getByLabelText(/min price/i), "100");
    await user.type(screen.getByLabelText(/max price/i), "25");
    await user.click(screen.getByRole("button", { name: /apply filters/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /minimum price cannot exceed maximum price/i
    );
    expect(searchSpy).not.toHaveBeenCalled();

    // Invalid date range (start > end)
    await user.clear(screen.getByLabelText(/min price/i));
    await user.clear(screen.getByLabelText(/max price/i));
    await user.type(screen.getByLabelText(/start date/i), "2099-09-10");
    await user.type(screen.getByLabelText(/end date/i), "2099-09-01");
    await user.click(screen.getByRole("button", { name: /apply filters/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /start date cannot be after end date/i
    );
    expect(searchSpy).not.toHaveBeenCalled();

    // Valid range reaches API and surfaces 422 errors
    await user.clear(screen.getByLabelText(/start date/i));
    await user.type(screen.getByLabelText(/start date/i), "2099-08-01");
    await user.click(screen.getByRole("button", { name: /apply filters/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/invalid filter parameters/i);
    expect(searchSpy).toHaveBeenCalledTimes(1);
  });

  it("enforces ticket quantity rules, exact past datetime check, and keeps available seats intact on invalid booking", async () => {
    localStorage.setItem(TOKEN_STORAGE_KEY, makeUserToken());
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([upcomingEvent]);
    const bookSpy = vi.spyOn(bookingsApi, "bookEvent");

    const user = userEvent.setup();
    const { unmount } = render(
      <MemoryRouter initialEntries={["/events/10"]}>
        <AuthProvider>
          <Routes>
            <Route path="/events/:eventId" element={<EventDetailsPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Indie Acoustic Night")).toBeInTheDocument();
    expect(screen.getByText("5 of 80 seats available")).toBeInTheDocument();

    const ticketsInput = screen.getByLabelText(/tickets/i);
    for (const invalidQty of ["", "0", "-3", "2.5"]) {
      await user.clear(ticketsInput);
      if (invalidQty) {
        await user.type(ticketsInput, invalidQty);
      }
      await user.click(screen.getByRole("button", { name: /book tickets/i }));
      expect(await screen.findByRole("alert")).toHaveTextContent(
        /valid whole number of tickets/i
      );
      expect(bookSpy).not.toHaveBeenCalled();
      expect(screen.getByText("5 of 80 seats available")).toBeInTheDocument();
    }

    // Exceeding available seats
    await user.clear(ticketsInput);
    await user.type(ticketsInput, "6");
    await user.click(screen.getByRole("button", { name: /book tickets/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /only 5 seat\(s\) remain available/i
    );
    expect(bookSpy).not.toHaveBeenCalled();
    expect(screen.getByText("5 of 80 seats available")).toBeInTheDocument();
    unmount();

    // Exact datetime check: 5 minutes in the past on the same calendar day is disabled
    const fiveMinutesAgo = new Date(Date.now() - 5 * 60 * 1000).toISOString();
    const startedTodayEvent = {
      ...upcomingEvent,
      id: 11,
      name: "Started Today Show",
      event_date: fiveMinutesAgo,
    };

    render(
      <MemoryRouter
        initialEntries={[{ pathname: "/events/11", state: { event: startedTodayEvent } }]}
      >
        <AuthProvider>
          <Routes>
            <Route path="/events/:eventId" element={<EventDetailsPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Started Today Show")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /event passed/i })).toBeDisabled();
  });

  it("displays event details and backend stored price snapshot in booking confirmation", async () => {
    localStorage.setItem(TOKEN_STORAGE_KEY, makeUserToken());
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([
      upcomingEvent,
      { ...upcomingEvent, available_seats: 2 },
    ]);
    // Backend price snapshot differs from client calculation to verify server snapshot is trusted
    vi.spyOn(bookingsApi, "bookEvent").mockResolvedValueOnce({
      id: 505,
      event_id: 10,
      user_id: 9,
      tickets: 3,
      total_price: "149.97",
      booking_date: "2026-12-12T17:20:00Z",
      status: "Confirmed",
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/events/10"]}>
        <AuthProvider>
          <Routes>
            <Route path="/events/:eventId" element={<EventDetailsPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    const ticketsInput = await screen.findByLabelText(/tickets/i);
    const decreaseBtn = screen.getByRole("button", { name: /decrease quantity/i });
    const increaseBtn = screen.getByRole("button", { name: /increase quantity/i });
    expect(decreaseBtn).toBeDisabled();
    await user.click(increaseBtn);
    await user.click(increaseBtn);
    expect(ticketsInput).toHaveValue(3);
    expect(decreaseBtn).toBeEnabled();
    await user.click(decreaseBtn);
    expect(ticketsInput).toHaveValue(2);
    await user.click(increaseBtn);
    expect(ticketsInput).toHaveValue(3);
    await user.click(screen.getByRole("button", { name: /book tickets/i }));

    const confirmation = await screen.findByRole("status");
    expect(confirmation).toHaveTextContent(/booking confirmed!/i);
    expect(confirmation).toHaveTextContent(/indie acoustic night/i);
    expect(confirmation).toHaveTextContent(/lantern theater/i);
    expect(confirmation).toHaveTextContent(/booking id: #505/i);
    expect(confirmation).toHaveTextContent(/tickets: 3/i);
    expect(confirmation).toHaveTextContent(/₹149\.97/);
    expect(confirmation).toHaveTextContent(/confirmed/i);
    expect(
      within(confirmation).getByRole("link", { name: /view my bookings/i })
    ).toHaveAttribute("href", "/my-bookings");
  });

  it("distinguishes Confirmed vs Cancelled bookings and handles backend cancellation errors on MyBookingsPage", async () => {
    localStorage.setItem(TOKEN_STORAGE_KEY, makeUserToken());
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([upcomingEvent]);
    vi.spyOn(bookingsApi, "getMyBookings").mockResolvedValueOnce([
      {
        id: 601,
        event_id: 10,
        user_id: 9,
        tickets: 2,
        total_price: "99.98",
        booking_date: "2026-12-12T15:00:00Z",
        status: "Confirmed",
      },
      {
        id: 602,
        event_id: 10,
        user_id: 9,
        tickets: 1,
        total_price: "49.99",
        booking_date: "2026-12-12T14:00:00Z",
        status: "Cancelled",
      },
    ]);
    vi.spyOn(bookingsApi, "cancelBooking")
      .mockRejectedValueOnce(new ApiError("Cancellation closed for this event", 400))
      .mockResolvedValueOnce({
        id: 601,
        event_id: 10,
        user_id: 9,
        tickets: 2,
        total_price: "99.98",
        booking_date: "2026-12-12T15:00:00Z",
        status: "Cancelled",
      });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/my-bookings"]}>
        <AuthProvider>
          <MyBookingsPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Booking #601")).toBeInTheDocument();
    expect(screen.getByText("Booking #602")).toBeInTheDocument();

    const firstCard = screen.getByText("Booking #601").closest("article");
    const secondCard = screen.getByText("Booking #602").closest("article");

    expect(within(firstCard).getByText("Confirmed")).toBeInTheDocument();
    expect(
      within(firstCard).getByRole("button", { name: /cancel booking/i })
    ).toBeEnabled();

    expect(within(secondCard).getByText("Cancelled")).toBeInTheDocument();
    expect(
      within(secondCard).queryByRole("button", { name: /cancel booking/i })
    ).not.toBeInTheDocument();

    // Backend rejection surfaces error without marking booking Cancelled
    await user.click(within(firstCard).getByRole("button", { name: /cancel booking/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /cancellation closed for this event/i
    );
    expect(within(firstCard).getByText("Confirmed")).toBeInTheDocument();

    // Subsequent valid cancellation updates status to Cancelled and hides Cancel button
    await user.click(within(firstCard).getByRole("button", { name: /cancel booking/i }));
    await waitFor(() => {
      expect(within(firstCard).getByText("Cancelled")).toBeInTheDocument();
    });
    expect(
      within(firstCard).queryByRole("button", { name: /cancel booking/i })
    ).not.toBeInTheDocument();
  });

  it("navigates across the authenticated User Dashboard -> Event Details -> My Bookings -> Dashboard flow", async () => {
    localStorage.setItem(TOKEN_STORAGE_KEY, makeUserToken());
    const listSpy = vi
      .spyOn(eventsApi, "listUpcoming")
      .mockResolvedValueOnce([upcomingEvent])
      .mockResolvedValueOnce([{ ...upcomingEvent, available_seats: 3 }])
      .mockResolvedValueOnce([{ ...upcomingEvent, available_seats: 3 }])
      .mockResolvedValueOnce([upcomingEvent]);

    const booking = {
      id: 701,
      event_id: 10,
      user_id: 9,
      tickets: 2,
      total_price: "99.98",
      booking_date: "2026-12-12T16:00:00Z",
      status: "Confirmed",
    };
    vi.spyOn(bookingsApi, "bookEvent").mockResolvedValueOnce(booking);
    vi.spyOn(bookingsApi, "getMyBookings").mockResolvedValueOnce([booking]);
    vi.spyOn(bookingsApi, "cancelBooking").mockResolvedValueOnce({
      ...booking,
      status: "Cancelled",
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Indie Acoustic Night")).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: /view details/i }));

    const ticketsInput = await screen.findByLabelText(/tickets/i);
    await user.clear(ticketsInput);
    await user.type(ticketsInput, "2");
    await user.click(screen.getByRole("button", { name: /book tickets/i }));

    const confirmation = await screen.findByRole("status");
    await user.click(within(confirmation).getByRole("link", { name: /view my bookings/i }));

    expect(await screen.findByText("Booking #701")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /cancel booking/i }));
    expect(await screen.findByText("Cancelled")).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: /^user dashboard$/i }));
    expect(await screen.findByText("5 / 80 seats")).toBeInTheDocument();
    expect(listSpy).toHaveBeenCalled();
  });
});
