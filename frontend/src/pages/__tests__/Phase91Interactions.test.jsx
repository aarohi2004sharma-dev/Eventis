import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import App from "../../App.jsx";
import { AuthProvider } from "../../context/AuthContext.jsx";
import EventsPage from "../EventsPage.jsx";
import EventDetailsPage from "../EventDetailsPage.jsx";
import MyBookingsPage from "../MyBookingsPage.jsx";
import { bookingsApi, eventsApi } from "../../api/client.js";
import { TOKEN_STORAGE_KEY } from "../../utils/jwt.js";

function makeJwt(payload) {
  const encode = (obj) =>
    btoa(JSON.stringify(obj))
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
  return `${encode({ alg: "HS256", typ: "JWT" })}.${encode(payload)}.sig`;
}

const upcomingEvent = {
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
};

describe("Additional Phase 9.1 coverage", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("EventsPage resets filters and reloads upcoming events", async () => {
    const listSpy = vi
      .spyOn(eventsApi, "listUpcoming")
      .mockResolvedValue([upcomingEvent]);
    vi.spyOn(eventsApi, "search").mockResolvedValueOnce([]);

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/"]}>
        <AuthProvider>
          <EventsPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Sunset Jazz Festival")).toBeInTheDocument();

    const nameInput = screen.getByLabelText(/event name/i);
    await user.type(nameInput, "Nonexistent");
    await user.click(screen.getByRole("button", { name: /apply filters/i }));

    expect(
      await screen.findByText(/no upcoming events match your search filters/i)
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^reset$/i }));

    await waitFor(() => {
      expect(listSpy).toHaveBeenCalledTimes(2);
    });
    expect(nameInput).toHaveValue("");
    expect(await screen.findByText("Sunset Jazz Festival")).toBeInTheDocument();
  });

  it("EventDetailsPage updates live total price and rejects non-integer quantity", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    localStorage.setItem(
      TOKEN_STORAGE_KEY,
      makeJwt({ sub: "user@example.com", role: "User", exp: futureExp })
    );
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce([upcomingEvent]);
    const bookSpy = vi.spyOn(bookingsApi, "bookEvent");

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
    expect(screen.getAllByText("₹49.99").length).toBeGreaterThanOrEqual(2);

    const ticketsInput = screen.getByLabelText(/tickets/i);
    await user.clear(ticketsInput);
    await user.type(ticketsInput, "3");
    expect(screen.getByText("₹149.97")).toBeInTheDocument();

    await user.clear(ticketsInput);
    await user.type(ticketsInput, "1.5");
    await user.click(screen.getByRole("button", { name: /book tickets/i }));

    expect(
      await screen.findByText(/valid whole number of tickets/i)
    ).toBeInTheDocument();
    expect(bookSpy).not.toHaveBeenCalled();
  });

  it("MyBookingsPage disables cancellation for past-event confirmed bookings", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    localStorage.setItem(
      TOKEN_STORAGE_KEY,
      makeJwt({ sub: "user@example.com", role: "User", exp: futureExp })
    );

    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce([upcomingEvent]);
    vi.spyOn(bookingsApi, "getMyBookings").mockResolvedValueOnce([
      {
        id: 202,
        event_id: 999,
        user_id: 5,
        tickets: 1,
        total_price: "30.00",
        booking_date: "2025-01-10T09:00:00Z",
        status: "Confirmed",
      },
    ]);

    render(
      <MemoryRouter initialEntries={["/my-bookings"]}>
        <AuthProvider>
          <MyBookingsPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText(/past or archived event/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /cancel booking/i })).toBeDisabled();
  });

  it("Layout displays auth navigation and logs user out", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    localStorage.setItem(
      TOKEN_STORAGE_KEY,
      makeJwt({ sub: "maya@example.com", role: "User", exp: futureExp })
    );
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce([]);

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("maya@example.com")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /^my bookings$/i })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /logout/i }));

    const primaryNav = screen.getByRole("navigation", { name: /primary navigation/i });
    expect(within(primaryNav).queryByRole("link", { name: /sign in/i })).not.toBeInTheDocument();
    expect(within(primaryNav).getByRole("link", { name: /register/i })).toHaveAttribute(
      "href",
      "/register"
    );
    expect(localStorage.getItem(TOKEN_STORAGE_KEY)).toBeNull();
  });
});
