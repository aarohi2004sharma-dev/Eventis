import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import App from "../../App.jsx";
import { AuthProvider } from "../../context/AuthContext.jsx";
import { ApiError, authApi, bookingsApi, eventsApi } from "../../api/client.js";
import { TOKEN_STORAGE_KEY } from "../../utils/jwt.js";

function makeJwt(payload) {
  const encode = (obj) =>
    btoa(JSON.stringify(obj))
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
  return `${encode({ alg: "HS256", typ: "JWT" })}.${encode(payload)}.sig`;
}

const baseEvent = {
  id: 1,
  event_code: "EVT-101",
  name: "Jazz Festival",
  venue: "City Arena",
  category: "Music",
  event_date: "2099-07-10T19:00:00Z",
  ticket_price: "50.00",
  total_seats: 100,
  available_seats: 50,
  created_at: "2026-01-01T00:00:00Z",
};

describe("Step 4: Complete SPA Integration & Cross-Role Verification", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("handles unknown routes (*), /events alias, and direct /events/:id access per role", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const userToken = makeJwt({ sub: "user@example.com", role: "User", exp: futureExp });
    const adminToken = makeJwt({ sub: "admin@gmail.com", role: "Admin", exp: futureExp });
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([baseEvent]);

    // Guest unknown route -> /login
    const { unmount: unmountGuest } = render(
      <MemoryRouter initialEntries={["/unknown-page"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(
      await screen.findByRole("heading", { name: /sign in to eventis/i })
    ).toBeInTheDocument();
    unmountGuest();

    // User /events alias -> /dashboard
    localStorage.setItem(TOKEN_STORAGE_KEY, userToken);
    const { unmount: unmountUserAlias } = render(
      <MemoryRouter initialEntries={["/events"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(await screen.findByText("Jazz Festival")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /user dashboard/i })).toHaveAttribute(
      "aria-current",
      "page"
    );
    unmountUserAlias();

    // Admin direct refresh on missing /events/999 shows Back to Admin Dashboard
    localStorage.setItem(TOKEN_STORAGE_KEY, adminToken);
    render(
      <MemoryRouter initialEntries={["/events/999"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(
      await screen.findByRole("heading", { name: /event unavailable/i })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /back to admin dashboard/i })
    ).toHaveAttribute("href", "/admin");
  });

  it("keeps a valid User logged in on 403 API responses while logging out and redirecting on 401", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const userToken = makeJwt({ sub: "user@example.com", role: "User", exp: futureExp });
    localStorage.setItem(TOKEN_STORAGE_KEY, userToken);

    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([baseEvent]);
    vi.spyOn(bookingsApi, "getMyBookings").mockResolvedValueOnce([
      {
        id: 11,
        event_id: 1,
        user_id: 2,
        tickets: 1,
        total_price: "50.00",
        booking_date: "2026-12-12T10:00:00Z",
        status: "Confirmed",
      },
    ]);
    vi.spyOn(bookingsApi, "cancelBooking").mockRejectedValueOnce(
      new ApiError("You are not authorized to cancel this booking", 403)
    );

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/my-bookings"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Booking #11")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /cancel booking/i }));

    // 403 shows error banner but keeps User authenticated on /my-bookings
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /not authorized to cancel this booking/i
    );
    expect(localStorage.getItem(TOKEN_STORAGE_KEY)).toBe(userToken);
    expect(screen.getByRole("button", { name: /logout/i })).toBeInTheDocument();

    // Simulated 401 from an authenticated endpoint logs out and redirects to /login
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    act(() => {
      window.dispatchEvent(new CustomEvent("eventis:unauthorized"));
    });

    expect(
      await screen.findByRole("heading", { name: /sign in to eventis/i })
    ).toBeInTheDocument();
  });

  it("executes cross-role SPA workflow: User books -> logs out -> Admin adds seats -> logs out -> User cancels", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const userToken = makeJwt({ sub: "alex@example.com", role: "User", exp: futureExp });
    const adminToken = makeJwt({ sub: "admin@gmail.com", role: "Admin", exp: futureExp });

    // Shared stateful mock DB for cross-role SPA integration
    let currentEvent = { ...baseEvent };
    let currentBooking = null;

    vi.spyOn(authApi, "login").mockImplementation(async ({ email }) => {
      if (email === "admin@gmail.com") {
        return { access_token: adminToken, token_type: "bearer" };
      }
      return { access_token: userToken, token_type: "bearer" };
    });
    vi.spyOn(eventsApi, "listUpcoming").mockImplementation(async () => [currentEvent]);
    vi.spyOn(bookingsApi, "bookEvent").mockImplementation(async (_id, tickets) => {
      currentEvent = {
        ...currentEvent,
        available_seats: currentEvent.available_seats - tickets,
      };
      currentBooking = {
        id: 901,
        event_id: 1,
        user_id: 3,
        tickets,
        total_price: (50 * tickets).toFixed(2),
        booking_date: "2026-12-12T17:40:00Z",
        status: "Confirmed",
      };
      return currentBooking;
    });
    vi.spyOn(eventsApi, "addSeats").mockImplementation(async (_id, seats) => {
      currentEvent = {
        ...currentEvent,
        total_seats: currentEvent.total_seats + seats,
        available_seats: currentEvent.available_seats + seats,
      };
      return currentEvent;
    });
    vi.spyOn(bookingsApi, "getMyBookings").mockImplementation(async () =>
      currentBooking ? [currentBooking] : []
    );
    vi.spyOn(bookingsApi, "cancelBooking").mockImplementation(async () => {
      currentEvent = {
        ...currentEvent,
        available_seats: currentEvent.available_seats + currentBooking.tickets,
      };
      currentBooking = { ...currentBooking, status: "Cancelled" };
      return currentBooking;
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    // 1. User logs in -> /dashboard -> books 2 seats (50 -> 48)
    await user.type(await screen.findByLabelText(/email/i), "alex@example.com");
    await user.type(screen.getByLabelText(/password/i), "UserPass123!");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByText("50 / 100 seats")).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: /view details/i }));
    const ticketsInput = await screen.findByLabelText(/tickets/i);
    await user.clear(ticketsInput);
    await user.type(ticketsInput, "2");
    await user.click(screen.getByRole("button", { name: /book tickets/i }));
    expect(await screen.findByRole("status")).toHaveTextContent(/₹100/);

    // 2. User logs out -> Admin logs in -> /admin -> adds 10 seats (48/100 -> 58/110)
    await user.click(screen.getByRole("button", { name: /logout/i }));
    await user.type(await screen.findByLabelText(/email/i), "admin@gmail.com");
    await user.type(screen.getByLabelText(/password/i), "admin123");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    const adminCard = (await screen.findByText("Jazz Festival")).closest("article");
    expect(within(adminCard).getByText("48 / 100 seats")).toBeInTheDocument();
    await user.type(within(adminCard).getByLabelText(/seats to add/i), "10");
    await user.click(within(adminCard).getByRole("button", { name: /add seats/i }));
    expect(await within(adminCard).findByText("58 / 110 seats")).toBeInTheDocument();

    // 3. Admin logs out -> User logs back in -> sees 58/110 -> cancels booking -> 60/110
    await user.click(screen.getByRole("button", { name: /logout/i }));
    await user.type(await screen.findByLabelText(/email/i), "alex@example.com");
    await user.type(screen.getByLabelText(/password/i), "UserPass123!");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByText("58 / 110 seats")).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: /^my bookings$/i }));
    await user.click(await screen.findByRole("button", { name: /cancel booking/i }));
    expect(await screen.findByText("Cancelled")).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: /^user dashboard$/i }));
    await waitFor(() => {
      expect(screen.getByText("60 / 110 seats")).toBeInTheDocument();
    });
  });
});
