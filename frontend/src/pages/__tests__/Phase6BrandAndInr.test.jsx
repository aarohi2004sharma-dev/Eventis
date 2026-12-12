import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import App from "../../App.jsx";
import { AuthProvider } from "../../context/AuthContext.jsx";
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

const sampleInrEvent = {
  id: 1,
  event_code: "EVT-701",
  name: "Mumbai Classical Evening",
  venue: "NCPA Tata Theatre",
  category: "Music",
  event_date: "2099-11-15T19:00:00Z",
  ticket_price: "12500.00",
  total_seats: 200,
  available_seats: 85,
  created_at: "2026-01-01T00:00:00Z",
};

describe("Step 6: Eventis Logo Integration & INR Currency Formatting", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders the official Eventis logo in the header and on Login/Register pages", async () => {
    const { unmount } = render(
      <MemoryRouter initialEntries={["/login"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    const loginLogos = await screen.findAllByRole("img", { name: /eventis/i });
    expect(loginLogos.length).toBeGreaterThanOrEqual(2);
    for (const logo of loginLogos) {
      expect(logo).toHaveAttribute("src", "/images/eventis-logo.png");
    }
    unmount();

    render(
      <MemoryRouter initialEntries={["/register"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    const registerLogos = await screen.findAllByRole("img", { name: /eventis/i });
    expect(registerLogos.length).toBeGreaterThanOrEqual(2);
    for (const logo of registerLogos) {
      expect(logo).toHaveAttribute("src", "/images/eventis-logo.png");
    }
  });

  it("displays INR (₹) pricing, Indian grouping, and INR labels across User Dashboard, Event Details, My Bookings, and Admin Dashboard", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const userToken = makeJwt({ sub: "aarav@example.com", role: "User", exp: futureExp });
    const adminToken = makeJwt({ sub: "admin@gmail.com", role: "Admin", exp: futureExp });

    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([sampleInrEvent]);
    vi.spyOn(bookingsApi, "getMyBookings").mockResolvedValue([
      {
        id: 88,
        event_id: 1,
        user_id: 5,
        tickets: 2,
        total_price: "25000.00",
        booking_date: "2026-12-12T10:00:00Z",
        status: "Confirmed",
      },
    ]);

    localStorage.setItem(TOKEN_STORAGE_KEY, userToken);
    const { unmount: unmountDash } = render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("₹12,500")).toBeInTheDocument();
    expect(screen.getByLabelText(/min price \(₹\)/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/max price \(₹\)/i)).toBeInTheDocument();
    expect(screen.queryByText(/\$/i)).not.toBeInTheDocument();
    // Only the header logo appears on dashboard (not repeated in body)
    expect(screen.getAllByRole("img", { name: /eventis/i })).toHaveLength(1);
    unmountDash();

    const { unmount: unmountDetails } = render(
      <MemoryRouter initialEntries={["/events/1"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(await screen.findByText("Mumbai Classical Evening")).toBeInTheDocument();
    expect(screen.getAllByText("₹12,500").length).toBeGreaterThanOrEqual(2);
    unmountDetails();

    const { unmount: unmountBookings } = render(
      <MemoryRouter initialEntries={["/my-bookings"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(await screen.findByText("₹25,000")).toBeInTheDocument();
    unmountBookings();

    localStorage.setItem(TOKEN_STORAGE_KEY, adminToken);
    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(await screen.findByText("₹12,500")).toBeInTheDocument();
    expect(screen.getByLabelText(/ticket price \(₹\)/i)).toBeInTheDocument();
  });
});
