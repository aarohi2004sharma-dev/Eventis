import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import App from "../../App.jsx";
import { AuthProvider } from "../../context/AuthContext.jsx";
import { authApi, bookingsApi, eventsApi } from "../../api/client.js";
import { TOKEN_STORAGE_KEY } from "../../utils/jwt.js";

function makeJwt(payload) {
  const encode = (obj) =>
    btoa(JSON.stringify(obj))
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
  return `${encode({ alg: "HS256", typ: "JWT" })}.${encode(payload)}.sig`;
}

const sampleEvent = {
  id: 1,
  event_code: "EVT-500",
  name: "City Symphony Night",
  venue: "Grand Concert Hall",
  category: "Music",
  event_date: "2099-09-20T19:30:00Z",
  ticket_price: "60.00",
  total_seats: 120,
  available_seats: 40,
  created_at: "2026-01-05T00:00:00Z",
};

describe("Phase 9.3 responsive navigation, accessibility, and workflow regressions", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("provides skip-to-content link, main landmark, and accessible mobile navigation toggle", async () => {
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([]);

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByRole("heading", { name: /sign in to eventis/i })).toBeInTheDocument();

    const skipLink = screen.getByRole("link", { name: /skip to main content/i });
    expect(skipLink).toHaveAttribute("href", "#main-content");
    expect(screen.getByRole("main")).toHaveAttribute("id", "main-content");

    const menuToggle = screen.getByRole("button", { name: /toggle navigation menu|menu/i });
    const nav = screen.getByRole("navigation", { name: /primary navigation/i });
    const navId = menuToggle.getAttribute("aria-controls");
    expect(navId).toBeTruthy();
    expect(nav).toHaveAttribute("id", navId);
    expect(menuToggle).toHaveAttribute("aria-expanded", "false");

    await user.click(menuToggle);
    expect(menuToggle).toHaveAttribute("aria-expanded", "true");

    await user.keyboard("{Escape}");
    expect(menuToggle).toHaveAttribute("aria-expanded", "false");
    expect(menuToggle).toHaveFocus();

    await user.click(menuToggle);
    expect(menuToggle).toHaveAttribute("aria-expanded", "true");

    await user.click(within(nav).getByRole("link", { name: /sign in/i }));
    expect(
      await screen.findByRole("heading", { name: /sign in to eventis/i })
    ).toBeInTheDocument();
    expect(menuToggle).toHaveAttribute("aria-expanded", "false");
  });

  it("exposes accessible loading statuses, live results summary, and aria-invalid form states", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    localStorage.setItem(
      TOKEN_STORAGE_KEY,
      makeJwt({ sub: "user@example.com", role: "User", exp: futureExp })
    );

    let resolveEvents;
    vi.spyOn(eventsApi, "listUpcoming").mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveEvents = resolve;
        })
    );

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    const loadingStatus = screen.getByRole("status");
    expect(loadingStatus).toHaveTextContent(/loading upcoming events/i);

    resolveEvents([sampleEvent]);
    expect(await screen.findByText("City Symphony Night")).toBeInTheDocument();

    const countStatus = screen.getByText(/1 event/i);
    expect(countStatus).toHaveAttribute("aria-live", "polite");

    await user.click(screen.getByRole("button", { name: /logout/i }));
    await user.click(
      within(screen.getByRole("navigation", { name: /primary navigation/i })).getByRole(
        "link",
        { name: /sign in/i }
      )
    );
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /please enter both your email and password/i
    );
    expect(screen.getByLabelText(/email/i)).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByLabelText(/password/i)).toHaveAttribute("aria-invalid", "true");

    await user.click(screen.getByRole("link", { name: /create an account/i }));
    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/please enter your full name/i);
    expect(screen.getByLabelText(/full name/i)).toHaveAttribute("aria-invalid", "true");
  });

  it("completes full end-to-end user workflow: register -> login -> filter -> book -> cancel", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const userToken = makeJwt({ sub: "rina@example.com", role: "User", exp: futureExp });

    const registerSpy = vi.spyOn(authApi, "register").mockResolvedValueOnce({
      id: 7,
      name: "Rina",
      email: "rina@example.com",
      role: "User",
    });
    const loginSpy = vi.spyOn(authApi, "login").mockResolvedValueOnce({
      access_token: userToken,
      token_type: "bearer",
    });

    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([sampleEvent]);
    vi.spyOn(eventsApi, "search").mockResolvedValueOnce([sampleEvent]);

    const bookingRecord = {
      id: 301,
      event_id: 1,
      user_id: 7,
      tickets: 2,
      total_price: "120.00",
      booking_date: "2026-12-12T12:00:00Z",
      status: "Confirmed",
    };

    vi.spyOn(bookingsApi, "bookEvent").mockResolvedValueOnce(bookingRecord);
    vi.spyOn(bookingsApi, "getMyBookings").mockResolvedValueOnce([bookingRecord]);
    vi.spyOn(bookingsApi, "cancelBooking").mockResolvedValueOnce({
      ...bookingRecord,
      status: "Cancelled",
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/register"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    await user.type(screen.getByLabelText(/full name/i), "Rina");
    await user.type(screen.getByLabelText(/email/i), "rina@example.com");
    await user.type(screen.getByLabelText(/password/i), "Password123!");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(registerSpy).toHaveBeenCalledTimes(1);
    expect(
      await screen.findByRole("heading", { name: /sign in to eventis/i })
    ).toBeInTheDocument();

    expect(screen.getByLabelText(/email/i)).toHaveValue("rina@example.com");
    await user.type(screen.getByLabelText(/password/i), "Password123!");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(loginSpy).toHaveBeenCalledTimes(1);
    expect(await screen.findByText("City Symphony Night")).toBeInTheDocument();

    await user.type(screen.getByLabelText(/event name/i), "Symphony");
    await user.click(screen.getByRole("button", { name: /apply filters/i }));
    await user.click(await screen.findByRole("link", { name: /view details/i }));

    expect(
      await screen.findByRole("heading", { name: "City Symphony Night" })
    ).toBeInTheDocument();
    const ticketsInput = screen.getByLabelText(/tickets/i);
    await user.clear(ticketsInput);
    await user.type(ticketsInput, "2");
    await user.click(screen.getByRole("button", { name: /book tickets/i }));

    expect(await screen.findByText(/booking confirmed!/i)).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: /view my bookings/i }));

    expect(await screen.findByText("Booking #301")).toBeInTheDocument();
    expect(screen.getByText("Confirmed")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /cancel booking/i }));
    expect(await screen.findByText("Cancelled")).toBeInTheDocument();
  });

  it("completes full admin navigation and event lifecycle regression, and handles non-admin fallback", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const memberToken = makeJwt({ sub: "member@example.com", role: "User", exp: futureExp });
    const adminToken = makeJwt({ sub: "admin@example.com", role: "Admin", exp: futureExp });

    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([sampleEvent]);
    vi.spyOn(eventsApi, "create").mockResolvedValueOnce({
      ...sampleEvent,
      id: 2,
      event_code: "EVT-501",
      name: "Winter Gala",
      total_seats: 50,
      available_seats: 50,
    });
    vi.spyOn(eventsApi, "update").mockResolvedValueOnce({
      ...sampleEvent,
      id: 2,
      event_code: "EVT-501",
      name: "Winter Gala Deluxe",
      total_seats: 50,
      available_seats: 50,
    });
    vi.spyOn(eventsApi, "addSeats").mockResolvedValueOnce({
      ...sampleEvent,
      id: 2,
      event_code: "EVT-501",
      name: "Winter Gala Deluxe",
      total_seats: 65,
      available_seats: 65,
    });
    vi.spyOn(eventsApi, "remove").mockResolvedValueOnce(null);

    const user = userEvent.setup();

    // Non-admin user blocked at /admin can navigate back to home
    localStorage.setItem(TOKEN_STORAGE_KEY, memberToken);
    const { unmount } = render(
      <MemoryRouter initialEntries={["/admin"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(
      await screen.findByText(/access denied — admin access required/i)
    ).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: /back to upcoming events/i }));
    expect(await screen.findByRole("heading", { name: /upcoming events/i })).toBeInTheDocument();
    unmount();

    // Admin is routed to /admin and performs create -> edit/cancel -> update -> add seats -> delete
    localStorage.setItem(TOKEN_STORAGE_KEY, adminToken);
    render(
      <MemoryRouter initialEntries={["/"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(
      await screen.findByRole("heading", { name: /admin dashboard/i })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /^admin dashboard$/i })
    ).toHaveAttribute("href", "/admin");

    await user.type(screen.getByLabelText(/event code/i), "EVT-501");
    await user.type(screen.getByLabelText(/category/i), "Music");
    await user.type(screen.getByLabelText(/event name/i), "Winter Gala");
    await user.type(screen.getByLabelText(/venue/i), "Civic Center");
    await user.type(screen.getByLabelText(/event date/i), "2099-12-01T19:00");
    await user.type(screen.getByLabelText(/ticket price/i), "90.00");
    await user.type(screen.getByLabelText(/total seats/i), "50");
    await user.type(screen.getByLabelText(/available seats/i), "50");
    await user.click(screen.getByRole("button", { name: /create event/i }));

    const galaHeading = await screen.findByText("Winter Gala");
    const galaCard = galaHeading.closest("article");
    expect(galaCard).not.toBeNull();

    // Cancel edit returns form to Create mode
    await user.click(within(galaCard).getByRole("button", { name: /^edit$/i }));
    expect(screen.getByRole("heading", { name: /edit event/i })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /cancel edit/i }));
    expect(screen.getByRole("heading", { name: /create new event/i })).toBeInTheDocument();

    // Edit & save
    await user.click(within(galaCard).getByRole("button", { name: /^edit$/i }));
    const nameInput = screen.getByLabelText(/event name/i);
    await user.clear(nameInput);
    await user.type(nameInput, "Winter Gala Deluxe");
    await user.click(screen.getByRole("button", { name: /save changes/i }));

    const updatedCard = (await screen.findByText("Winter Gala Deluxe")).closest("article");
    const seatsInput = within(updatedCard).getByLabelText(/seats to add/i);
    await user.type(seatsInput, "15");
    await user.click(within(updatedCard).getByRole("button", { name: /add seats/i }));
    expect(await within(updatedCard).findByText(/65\s*\/\s*65 seats/i)).toBeInTheDocument();

    await user.click(within(updatedCard).getByRole("button", { name: /^delete$/i }));
    await user.click(within(updatedCard).getByRole("button", { name: /confirm delete/i }));
    await waitFor(() => {
      expect(screen.queryByText("Winter Gala Deluxe")).not.toBeInTheDocument();
    });
  });

  it("links validation errors with aria-invalid/aria-describedby and supports keyboard delete cancel on EventDetails and AdminDashboard", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const userToken = makeJwt({ sub: "user@example.com", role: "User", exp: futureExp });
    const adminToken = makeJwt({ sub: "admin@example.com", role: "Admin", exp: futureExp });
    localStorage.setItem(TOKEN_STORAGE_KEY, userToken);
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([sampleEvent]);

    const user = userEvent.setup();
    const { unmount } = render(
      <MemoryRouter initialEntries={["/events/1"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    const ticketsInput = await screen.findByLabelText(/tickets/i);
    await user.clear(ticketsInput);
    await user.type(ticketsInput, "0");
    await user.click(screen.getByRole("button", { name: /book tickets/i }));

    expect(await screen.findByRole("alert")).toHaveAttribute("id", "booking-error");
    expect(ticketsInput).toHaveAttribute("aria-invalid", "true");
    expect(ticketsInput).toHaveAttribute("aria-describedby", "booking-error");
    unmount();

    localStorage.setItem(TOKEN_STORAGE_KEY, adminToken);
    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("City Symphony Night")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /create event/i }));
    expect(await screen.findByRole("alert")).toHaveAttribute("id", "admin-form-error");
    expect(screen.getByLabelText(/event code/i)).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByLabelText(/event code/i)).toHaveAttribute(
      "aria-describedby",
      "admin-form-error"
    );

    const card = screen.getByText("City Symphony Night").closest("article");
    const editBtn = within(card).getByRole("button", { name: /^edit$/i });
    const deleteBtn = within(card).getByRole("button", { name: /^delete$/i });
    expect(editBtn).toHaveAccessibleDescription("City Symphony Night");
    expect(deleteBtn).toHaveAccessibleDescription("City Symphony Night");

    await user.click(deleteBtn);
    const confirmBtn = within(card).getByRole("button", { name: /confirm delete/i });
    expect(confirmBtn).toHaveFocus();

    await user.keyboard("{Escape}");
    await waitFor(() => {
      expect(
        within(card).queryByRole("button", { name: /confirm delete/i })
      ).not.toBeInTheDocument();
    });
    expect(within(card).getByRole("button", { name: /^delete$/i })).toHaveFocus();
  });
});
