import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import App from "../../App.jsx";
import { AuthProvider } from "../../context/AuthContext.jsx";
import { authApi, eventsApi } from "../../api/client.js";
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
  event_code: "EVT-101",
  name: "Autumn Jazz Gala",
  venue: "Blue Note Hall",
  category: "Music",
  event_date: "2099-10-15T19:00:00Z",
  ticket_price: "55.00",
  total_seats: 100,
  available_seats: 30,
  created_at: "2026-01-01T00:00:00Z",
};

describe("Phase 1: Login-first entry, role-based redirects, dashboards, and route protection", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("displays Login page at / for guests with Register link and without loading protected events", async () => {
    const listSpy = vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([sampleEvent]);

    render(
      <MemoryRouter initialEntries={["/"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(
      await screen.findByRole("heading", { name: /sign in to eventis/i })
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /create an account/i })).toHaveAttribute(
      "href",
      "/register"
    );
    expect(screen.queryByRole("link", { name: /^sign in$/i })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /^register$/i })).toHaveAttribute(
      "href",
      "/register"
    );
    expect(screen.queryByRole("link", { name: /^welcome$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /my bookings/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /admin/i })).not.toBeInTheDocument();
    expect(listSpy).not.toHaveBeenCalled();
  });

  it("redirects unauthenticated visitors from /dashboard and /events/:id to /login", async () => {
    for (const protectedPath of ["/dashboard", "/events/1", "/my-bookings", "/admin"]) {
      const { unmount } = render(
        <MemoryRouter initialEntries={[protectedPath]}>
          <AuthProvider>
            <App />
          </AuthProvider>
        </MemoryRouter>
      );

      expect(
        await screen.findByRole("heading", { name: /sign in to eventis/i })
      ).toBeInTheDocument();
      unmount();
    }
  });

  it("redirects Admin login to /admin, shows Admin-only nav, and clears auth back to Login on logout", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const adminToken = makeJwt({ sub: "owner.eventis@gmail.com", role: "Admin", exp: futureExp });

    vi.spyOn(authApi, "login").mockResolvedValueOnce({
      access_token: adminToken,
      token_type: "bearer",
    });
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([sampleEvent]);

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/login"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    await user.type(screen.getByLabelText(/email/i), "owner.eventis@gmail.com");
    await user.type(screen.getByLabelText(/password/i), "AdminPass123!");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(
      await screen.findByRole("heading", { name: /admin dashboard/i })
    ).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /^admin dashboard$/i })).not.toBeInTheDocument();
    expect(screen.getByText(/admin · owner\.eventis@gmail\.com/i)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /my bookings/i })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /logout/i }));

    expect(
      await screen.findByRole("heading", { name: /sign in to eventis/i })
    ).toBeInTheDocument();
    expect(localStorage.getItem(TOKEN_STORAGE_KEY)).toBeNull();
  });

  it("redirects User login to /dashboard, shows User Dashboard nav, and returns to Login on logout", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const userToken = makeJwt({ sub: "user@eventis.test", role: "User", exp: futureExp });

    vi.spyOn(authApi, "login").mockResolvedValueOnce({
      access_token: userToken,
      token_type: "bearer",
    });
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([sampleEvent]);

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/login"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    await user.type(screen.getByLabelText(/email/i), "user@eventis.test");
    await user.type(screen.getByLabelText(/password/i), "UserPass123!");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByText("Autumn Jazz Gala")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /user dashboard/i })).toHaveAttribute(
      "href",
      "/dashboard"
    );
    expect(screen.getByRole("link", { name: /^my bookings$/i })).toHaveAttribute(
      "href",
      "/my-bookings"
    );
    expect(screen.queryByRole("link", { name: /admin/i })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /logout/i }));
    expect(
      await screen.findByRole("heading", { name: /sign in to eventis/i })
    ).toBeInTheDocument();
    expect(localStorage.getItem(TOKEN_STORAGE_KEY)).toBeNull();
  });

  it("protects /my-bookings from Admin accounts and shows Admin read-only details on /events/:id", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const adminToken = makeJwt({ sub: "admin@eventis.test", role: "Admin", exp: futureExp });
    localStorage.setItem(TOKEN_STORAGE_KEY, adminToken);
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([sampleEvent]);

    const user = userEvent.setup();
    const { unmount } = render(
      <MemoryRouter initialEntries={["/my-bookings"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(
      await screen.findByRole("heading", { name: /standard user accounts only/i })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /go to admin dashboard/i })
    ).toHaveAttribute("href", "/admin");
    unmount();

    render(
      <MemoryRouter initialEntries={["/events/1"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(
      await screen.findByRole("heading", { name: "Autumn Jazz Gala" })
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /book tickets/i })).not.toBeInTheDocument();
    expect(screen.getByText(/administrator view/i)).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: /manage in admin dashboard/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: /admin dashboard/i })
      ).toBeInTheDocument();
    });
  });

  it("redirects already-authenticated users away from /, /login, and /register to their role dashboard", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    localStorage.setItem(
      TOKEN_STORAGE_KEY,
      makeJwt({ sub: "admin@eventis.test", role: "Admin", exp: futureExp })
    );
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([sampleEvent]);

    for (const authEntry of ["/", "/login", "/register"]) {
      const { unmount } = render(
        <MemoryRouter initialEntries={[authEntry]}>
          <AuthProvider>
            <App />
          </AuthProvider>
        </MemoryRouter>
      );

      expect(
        await screen.findByRole("heading", { name: /admin dashboard/i })
      ).toBeInTheDocument();
      unmount();
    }
  });

  it("does NOT grant Admin privileges to a .eventis@gmail.com email during registration or User-role login", async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    const userWithEventisEmailToken = makeJwt({
      sub: "alex.eventis@gmail.com",
      role: "User",
      exp: futureExp,
    });

    const registerSpy = vi.spyOn(authApi, "register").mockResolvedValueOnce({
      id: 22,
      name: "Alex",
      email: "alex.eventis@gmail.com",
      role: "User",
    });
    vi.spyOn(authApi, "login").mockResolvedValueOnce({
      access_token: userWithEventisEmailToken,
      token_type: "bearer",
    });
    vi.spyOn(eventsApi, "listUpcoming").mockResolvedValue([sampleEvent]);

    const user = userEvent.setup();
    const { unmount } = render(
      <MemoryRouter initialEntries={["/"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    await user.click(await screen.findByRole("link", { name: /create an account/i }));
    expect(
      await screen.findByRole("heading", { name: /create your account/i })
    ).toBeInTheDocument();
    expect(screen.queryByLabelText(/role/i)).not.toBeInTheDocument();

    await user.type(screen.getByLabelText(/full name/i), "Alex");
    await user.type(screen.getByLabelText(/email/i), "alex.eventis@gmail.com");
    await user.type(screen.getByLabelText(/password/i), "Password123!");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(registerSpy).toHaveBeenCalledWith({
      name: "Alex",
      email: "alex.eventis@gmail.com",
      password: "Password123!",
    });
    expect(
      await screen.findByRole("heading", { name: /sign in to eventis/i })
    ).toBeInTheDocument();

    await user.type(screen.getByLabelText(/password/i), "Password123!");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByText("Autumn Jazz Gala")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /user dashboard/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /admin/i })).not.toBeInTheDocument();
    unmount();

    // Direct attempt to visit /admin with User JWT + .eventis email must still be denied
    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(
      await screen.findByText(/access denied — admin access required/i)
    ).toBeInTheDocument();
  });
});
