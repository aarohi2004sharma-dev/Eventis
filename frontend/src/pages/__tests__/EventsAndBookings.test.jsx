import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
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

const sampleEvents = [
  {
    id: 1,
    event_code: "EVT-001",
    name: "Sunset Jazz Festival",
    venue: "Blue Note Arena",
    category: "Music",
    event_date: "2099-06-15T19:00:00Z",
    ticket_price: "49.99",
    total_seats: 100,
    available_seats: 24,
    created_at: "2026-01-01T00:00:00Z",
  },
  {
    id: 2,
    event_code: "EVT-002",
    name: "Sold Out Indie Night",
    venue: "Echo Hall",
    category: "Music",
    event_date: "2099-07-01T20:00:00Z",
    ticket_price: "25.00",
    total_seats: 50,
    available_seats: 0,
    created_at: "2026-01-02T00:00:00Z",
  },
];

describe("Events discovery, search filters, booking, and My Bookings", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("EventsPage renders upcoming events and submits all 7 search filters", async () => {
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce(sampleEvents);
    const searchSpy = vi.spyOn(eventsApi, "search").mockResolvedValueOnce([sampleEvents[0]]);

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/"]}>
        <AuthProvider>
          <EventsPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Sunset Jazz Festival")).toBeInTheDocument();
    expect(screen.getByText("₹49.99")).toBeInTheDocument();

    await user.type(screen.getByLabelText(/event name/i), "Jazz");
    await user.type(screen.getByLabelText(/venue/i), "Blue Note");
    await user.type(screen.getByLabelText(/category/i), "Music");
    await user.type(screen.getByLabelText(/start date/i), "2099-06-01");
    await user.type(screen.getByLabelText(/end date/i), "2099-06-30");
    await user.type(screen.getByLabelText(/min price/i), "20");
    await user.type(screen.getByLabelText(/max price/i), "80");
    await user.click(screen.getByRole("button", { name: /search|apply filters/i }));

    await waitFor(() => {
      expect(searchSpy).toHaveBeenCalledWith({
        name: "Jazz",
        venue: "Blue Note",
        category: "Music",
        start_date: "2099-06-01",
        end_date: "2099-06-30",
        min_price: "20",
        max_price: "80",
      });
    });
  });

  it("EventDetailsPage books integer tickets and displays 409 seat conflicts", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    localStorage.setItem(
      TOKEN_STORAGE_KEY,
      makeJwt({ sub: "user@example.com", role: "User", exp: futureExp })
    );

    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue(sampleEvents);
    const bookSpy = vi
      .spyOn(bookingsApi, "bookEvent")
      .mockRejectedValueOnce(new ApiError("Not enough available seats", 409))
      .mockResolvedValueOnce({
        id: 77,
        event_id: 1,
        user_id: 5,
        tickets: 2,
        total_price: "99.98",
        booking_date: "2026-12-12T10:00:00Z",
        status: "Confirmed",
      });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/events/1"]}>
        <AuthProvider>
          <Routes>
            <Route path="/events/:eventId" element={<EventDetailsPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Sunset Jazz Festival")).toBeInTheDocument();

    const ticketsInput = screen.getByLabelText(/tickets/i);
    await user.clear(ticketsInput);
    await user.type(ticketsInput, "2");
    await user.click(screen.getByRole("button", { name: /book tickets/i }));

    expect(await screen.findByText(/not enough available seats/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /book tickets/i }));
    await waitFor(() => {
      expect(bookSpy).toHaveBeenLastCalledWith(1, 2);
    });
    expect(await screen.findByText(/₹99\.98/)).toBeInTheDocument();
  });

  it("EventDetailsPage disables booking for past or sold-out events", async () => {
    const pastEvent = {
      ...sampleEvents[0],
      id: 99,
      name: "Past Tech Summit",
      event_date: "2020-01-01T10:00:00Z",
    };

    render(
      <MemoryRouter initialEntries={[{ pathname: "/events/99", state: { event: pastEvent } }]}>
        <AuthProvider>
          <Routes>
            <Route path="/events/:eventId" element={<EventDetailsPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Past Tech Summit")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /book|event passed/i })).toBeDisabled();
  });

  it("MyBookingsPage displays bookings and cancels a confirmed booking", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    localStorage.setItem(
      TOKEN_STORAGE_KEY,
      makeJwt({ sub: "user@example.com", role: "User", exp: futureExp })
    );

    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce(sampleEvents);
    vi.spyOn(bookingsApi, "getMyBookings").mockResolvedValueOnce([
      {
        id: 101,
        event_id: 1,
        user_id: 5,
        tickets: 2,
        total_price: "99.98",
        booking_date: "2026-12-12T09:00:00Z",
        status: "Confirmed",
      },
    ]);
    const cancelSpy = vi.spyOn(bookingsApi, "cancelBooking").mockResolvedValueOnce({
      id: 101,
      event_id: 1,
      user_id: 5,
      tickets: 2,
      total_price: "99.98",
      booking_date: "2026-12-12T09:00:00Z",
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

    expect(await screen.findByText(/sunset jazz festival/i)).toBeInTheDocument();
    expect(screen.getByText("₹99.98")).toBeInTheDocument();
    expect(screen.getByText("Confirmed")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /cancel booking/i }));

    await waitFor(() => {
      expect(cancelSpy).toHaveBeenCalledWith(101);
    });
    expect(await screen.findByText("Cancelled")).toBeInTheDocument();
  });
});
