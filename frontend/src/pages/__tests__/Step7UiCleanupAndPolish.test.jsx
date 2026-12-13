import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import App from "../../App.jsx";
import { AuthProvider } from "../../context/AuthContext.jsx";
import { eventsApi } from "../../api/client.js";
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
  event_code: "EVT-801",
  name: "Pune Indie Live",
  venue: "Bal Gandharva Auditorium",
  category: "Music",
  event_date: "2099-10-10T19:00:00Z",
  ticket_price: "799.00",
  total_seats: 100,
  available_seats: 5,
  created_at: "2026-01-01T00:00:00Z",
};

describe("UI/UX improvement & non-functional button cleanup", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("removes decorative non-functional hero pill on User Dashboard while keeping View My Bookings link", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    localStorage.setItem(
      TOKEN_STORAGE_KEY,
      makeJwt({ sub: "user@example.com", role: "User", exp: futureExp })
    );
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce([sampleEvent]);

    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Pune Indie Live")).toBeInTheDocument();
    expect(screen.queryByText(/instant seat reservation/i)).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /view my bookings/i })).toHaveAttribute(
      "href",
      "/my-bookings"
    );
  });

  it("provides functional show/hide password toggle on Login and Register pages", async () => {
    const user = userEvent.setup();
    const { unmount } = render(
      <MemoryRouter initialEntries={["/login"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    const loginPassword = screen.getByLabelText(/password/i);
    const loginToggle = screen.getByRole("button", { name: /show characters/i });
    expect(loginPassword).toHaveAttribute("type", "password");
    expect(loginToggle).toHaveAttribute("aria-pressed", "false");

    await user.click(loginToggle);
    expect(loginPassword).toHaveAttribute("type", "text");
    expect(screen.getByRole("button", { name: /hide characters/i })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    unmount();

    render(
      <MemoryRouter initialEntries={["/register"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    const regPassword = screen.getByLabelText(/password/i);
    const regToggle = screen.getByRole("button", { name: /show characters/i });
    expect(regPassword).toHaveAttribute("type", "password");
    await user.click(regToggle);
    expect(regPassword).toHaveAttribute("type", "text");
  });

  it("clamps ticket quantity stepper safely when typed quantity exceeds available seats", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    localStorage.setItem(
      TOKEN_STORAGE_KEY,
      makeJwt({ sub: "user@example.com", role: "User", exp: futureExp })
    );
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce([sampleEvent]);

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/events/1"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    const ticketsInput = await screen.findByLabelText(/tickets/i);
    await user.clear(ticketsInput);
    await user.type(ticketsInput, "10");

    const increaseBtn = screen.getByRole("button", { name: /increase quantity/i });
    const decreaseBtn = screen.getByRole("button", { name: /decrease quantity/i });
    expect(increaseBtn).toBeDisabled();

    await user.click(decreaseBtn);
    expect(ticketsInput).toHaveValue(5);
  });

  it("displays clear editing event context when Admin clicks Edit", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    localStorage.setItem(
      TOKEN_STORAGE_KEY,
      makeJwt({ sub: "admin@gmail.com", role: "Admin", exp: futureExp })
    );
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce([sampleEvent]);

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Pune Indie Live")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^edit$/i }));

    expect(screen.getByText(/editing:\s*pune indie live/i)).toBeInTheDocument();
  });

  it("omits non-functional Sign In and Admin Dashboard links from primary header navigation", async () => {
    const { unmount } = render(
      <MemoryRouter initialEntries={["/login"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    const guestNav = await screen.findByRole("navigation", { name: /primary navigation/i });
    expect(within(guestNav).queryByRole("link", { name: /sign in/i })).not.toBeInTheDocument();
    expect(within(guestNav).getByRole("link", { name: /register/i })).toHaveAttribute(
      "href",
      "/register"
    );
    unmount();

    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    localStorage.setItem(
      TOKEN_STORAGE_KEY,
      makeJwt({ sub: "admin@gmail.com", role: "Admin", exp: futureExp })
    );
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValueOnce([sampleEvent]);

    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    const adminNav = await screen.findByRole("navigation", { name: /primary navigation/i });
    expect(
      within(adminNav).queryByRole("link", { name: /admin dashboard/i })
    ).not.toBeInTheDocument();
    expect(within(adminNav).getByRole("button", { name: /logout/i })).toBeInTheDocument();
  });
});
